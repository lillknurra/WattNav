"""Focused WattNav energy-entity adapter regressions with synthetic data."""
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"


class Entity:
    _entity_component_unrecorded_attributes = frozenset({"component_attribute"})
    _unrecorded_attributes = frozenset()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._unrecorded_attributes = (cls._entity_component_unrecorded_attributes
                                      | cls._unrecorded_attributes)


class CoordinatorEntity(Entity):
    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return True


class SensorEntity:
    pass


def load_module():
    sensor = types.ModuleType("homeassistant.components.sensor")
    sensor.SensorEntity = SensorEntity
    sensor.SensorDeviceClass = types.SimpleNamespace(POWER="power", ENERGY="energy", TIMESTAMP="timestamp", ENUM="enum")
    device_registry = types.ModuleType("homeassistant.helpers.device_registry")
    device_registry.DeviceInfo = lambda **kwargs: kwargs
    update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")
    update_coordinator.CoordinatorEntity = CoordinatorEntity
    entity = types.ModuleType("homeassistant.helpers.entity")
    entity.Entity = Entity
    const = types.ModuleType("homeassistant.const")
    const.UnitOfEnergy = types.SimpleNamespace(KILO_WATT_HOUR="kWh")
    const.UnitOfPower = types.SimpleNamespace(KILO_WATT="kW")
    package = types.ModuleType("offline_ev_sensor")
    package.__path__ = [str(ROOT)]
    energy_package = types.ModuleType("offline_ev_sensor.energy")
    energy_package.__path__ = [str(ROOT / "energy")]
    domain = types.ModuleType("offline_ev_sensor.const")
    domain.DOMAIN = "wattnav"
    modules = {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.components": types.ModuleType("homeassistant.components"),
        "homeassistant.components.sensor": sensor,
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.device_registry": device_registry,
        "homeassistant.helpers.entity": entity,
        "homeassistant.helpers.update_coordinator": update_coordinator,
        "homeassistant.const": const,
        "offline_ev_sensor": package,
        "offline_ev_sensor.energy": energy_package,
        "offline_ev_sensor.const": domain,
    }
    target = ROOT / "energy/ev_entities.py"
    spec = importlib.util.spec_from_file_location("offline_ev_sensor.energy.ev_entities", target)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


class EVPlanSensorTests(unittest.TestCase):
    def setUp(self):
        self.module = load_module()
        entry = types.SimpleNamespace(unique_id="planner", entry_id="planner-entry", title="Synthetic planner")
        self.make_sensor = lambda context: self.module.EVPlanSensor(
            types.SimpleNamespace(entry=entry, data=types.SimpleNamespace(site_context=context, result=None)),
            "network_import",
        )

    def test_network_import_reads_same_flat_equalizer_context_and_timestamp(self):
        context = {
            "status": "observed", "import_kw": 2.4,
            "observed_at": {"import_kw": "2026-12-27T12:15:00+00:00"},
        }
        sensor = self.make_sensor(context)
        self.assertEqual(sensor.native_value, 2.4)
        self.assertEqual(sensor.extra_state_attributes, {
            "data_quality": "observed",
            "observed_at": "2026-12-27T12:15:00+00:00",
            "timestamp_source": "ha_observation",
        })

    def test_missing_or_unavailable_equalizer_import_remains_unknown(self):
        for context in ({"status": "missing"}, {"status": "unavailable", "observed_at": {}}):
            sensor = self.make_sensor(context)
            self.assertIsNone(sensor.native_value)
            self.assertIsNone(sensor.extra_state_attributes["observed_at"])

    def test_stale_total_charger_power_remains_visible(self):
        entry = types.SimpleNamespace(unique_id="planner", entry_id="planner-entry", title="Synthetic planner")
        data = types.SimpleNamespace(site_context={
            "actual_ev_power": {"status": "stale", "power_kw": 3.2,
                                "observed_at": ["2026-12-27T12:15:00+00:00"]},
        }, result=None)
        sensor = self.module.EVPlanSensor(types.SimpleNamespace(entry=entry, data=data), "actual_ev_power")
        self.assertEqual(sensor.native_value, 3.2)
        self.assertEqual(sensor.extra_state_attributes["status"], "stale")

    def test_48_hour_plan_timeline_stays_live_but_exceeds_recorder_field_budget_only_if_recorded(self):
        from datetime import datetime, timedelta, timezone
        package = types.ModuleType("offline_ev_sensor")
        package.__path__ = [str(ROOT)]
        energy_package = types.ModuleType("offline_ev_sensor.energy")
        energy_package.__path__ = [str(ROOT / "energy")]
        with patch.dict(sys.modules, {"offline_ev_sensor": package, "offline_ev_sensor.energy": energy_package}):
            from offline_ev_sensor.energy.ev_runtime import AdvisorySnapshot, display_attributes
            from offline_ev_sensor.energy.ev_planner import EVJob, plan_ev
            from offline_ev_sensor.energy.model import PriceInterval
            from offline_ev_sensor.energy.validation import PriceHorizon, PriceSlot

            start = datetime(2026, 12, 30, 0, 0, tzinfo=timezone.utc)
            slots = tuple(PriceSlot(start + timedelta(minutes=15 * i),
                                    start + timedelta(minutes=15 * (i + 1)),
                                    PriceInterval(start + timedelta(minutes=15 * i),
                                                  start + timedelta(minutes=15 * (i + 1)), 1.0, 1.2), start)
                          for i in range(192))
            horizon = PriceHorizon(start, "XX1", "UTC", "synthetic", slots)
            job = EVJob("EV 1", 4, start + timedelta(hours=48), 4, True, "finish_by")
            result = plan_ev(horizon, (job,), 4)
            detail = {"alias": "EV 1", "charger_id": "synthetic", "charger": "Synthetic charger",
                      "status": "reported_soc", "required_kwh": 4, "target_pct": 80,
                      "confirmation_basis": "reported_soc"}
            data = AdvisorySnapshot("simulated", start, result, (detail,), {}, 4, horizon)
            attrs = display_attributes(data)
            sensor = self.module.EVPlanSensor(types.SimpleNamespace(entry=types.SimpleNamespace(
                unique_id="planner", title="Synthetic planner"), data=data), "status")
            self.assertEqual(sensor.extra_state_attributes, attrs)
            timeline = attrs["timeline"]
            self.assertEqual(len(timeline), 192)
            self.assertTrue(any(row["energy_kwh_by_ev"]["EV 1"] > 0 for row in timeline))
            self.assertAlmostEqual(sum(row["energy_kwh_by_ev"]["EV 1"] for row in timeline), 4)
            self.assertIn("timeline", sensor._unrecorded_attributes)
            self.assertIn("component_attribute", sensor._unrecorded_attributes)
            self.assertEqual(sensor.native_value, "simulated")
            self.assertEqual(attrs["goal_summary"][0]["target_pct"], 80)
            self.assertEqual(attrs["price_summary"]["total_slots"], 192)

            remaining = {key: value for key, value in attrs.items()
                         if key not in sensor._unrecorded_attributes}
            self.assertNotIn("timeline", remaining)
            self.assertIn("goal_summary", remaining)
            self.assertIn("price_summary", remaining)
            try:
                from homeassistant.components.recorder.util import get_serialized_attributes
            except ImportError:
                serialized = json.dumps(remaining, separators=(",", ":"), ensure_ascii=False)
                method = "local compact-JSON simulation (Recorder serializer unavailable)"
            else:
                serialized = get_serialized_attributes(remaining)
                method = "Home Assistant Recorder serializer"
            payload = serialized if isinstance(serialized, bytes) else str(serialized).encode("utf-8")
            print(f"{method}: {len(payload)} bytes after excluding timeline")
            self.assertLessEqual(len(payload), 16_384, f"{method}: {len(payload)} bytes")


if __name__ == "__main__":
    unittest.main()
