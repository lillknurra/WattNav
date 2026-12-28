"""Focused WattNav energy-entity adapter regressions with synthetic data."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"


class CoordinatorEntity:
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


if __name__ == "__main__":
    unittest.main()
