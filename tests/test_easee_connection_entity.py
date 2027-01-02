"""Published Easee connection entity updates from planner-only changes."""
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"


class CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator
        self.hass = coordinator.hass
        self.state_writes = 0

    @property
    def available(self):
        return True

    async def async_added_to_hass(self):
        return None

    async def async_will_remove_from_hass(self):
        return None

    def async_write_ha_state(self):
        self.state_writes += 1


def load_module(hass):
    binary_sensor = types.ModuleType("homeassistant.components.binary_sensor")
    binary_sensor.BinarySensorEntity = object
    binary_sensor.BinarySensorDeviceClass = types.SimpleNamespace(PLUG="plug", BATTERY_CHARGING="charging")
    sensor = types.ModuleType("homeassistant.components.sensor")
    sensor.SensorEntity = object
    sensor.SensorDeviceClass = types.SimpleNamespace(POWER="power", CURRENT="current", ENERGY="energy",
                                                     ENUM="enum", TIMESTAMP="timestamp", BATTERY="battery")
    sensor.SensorStateClass = types.SimpleNamespace(MEASUREMENT="measurement")
    const = types.ModuleType("homeassistant.const")
    const.PERCENTAGE = "%"
    const.UnitOfEnergy = types.SimpleNamespace(KILO_WATT_HOUR="kWh")
    const.UnitOfPower = types.SimpleNamespace(KILO_WATT="kW")
    const.UnitOfElectricCurrent = types.SimpleNamespace(AMPERE="A")
    device_registry = types.ModuleType("homeassistant.helpers.device_registry")
    device_registry.DeviceInfo = lambda **kwargs: kwargs
    entity = types.ModuleType("homeassistant.helpers.entity")
    entity.EntityCategory = types.SimpleNamespace(DIAGNOSTIC="diagnostic")
    update_coordinator = types.ModuleType("homeassistant.helpers.update_coordinator")
    update_coordinator.CoordinatorEntity = CoordinatorEntity

    package_name = "wattnav_connection_entity_tests"
    package = types.ModuleType(package_name)
    package.__path__ = [str(ROOT)]
    providers = types.ModuleType(package_name + ".providers")
    providers.__path__ = [str(ROOT / "providers")]
    easee = types.ModuleType(package_name + ".providers.easee")
    easee.__path__ = [str(ROOT / "providers/easee")]
    volkswagen = types.ModuleType(package_name + ".providers.volkswagen")
    volkswagen.__path__ = [str(ROOT / "providers/volkswagen")]
    volkswagen_model = types.ModuleType(package_name + ".providers.volkswagen.model")
    volkswagen_model.number = lambda value, minimum, maximum: float(value)
    energy = types.ModuleType(package_name + ".energy")
    energy.__path__ = [str(ROOT / "energy")]
    domain = types.ModuleType(package_name + ".const")
    domain.DOMAIN = "wattnav"
    assignments = types.ModuleType(package_name + ".energy.assignment_store")
    assignments.get_assignment_store = lambda _: hass.assignment_store
    modules = {
        "homeassistant": types.ModuleType("homeassistant"),
        "homeassistant.components": types.ModuleType("homeassistant.components"),
        "homeassistant.components.binary_sensor": binary_sensor,
        "homeassistant.components.sensor": sensor,
        "homeassistant.const": const,
        "homeassistant.helpers": types.ModuleType("homeassistant.helpers"),
        "homeassistant.helpers.device_registry": device_registry,
        "homeassistant.helpers.entity": entity,
        "homeassistant.helpers.update_coordinator": update_coordinator,
        package_name: package,
        package_name + ".providers": providers,
        package_name + ".providers.easee": easee,
        package_name + ".providers.volkswagen": volkswagen,
        package_name + ".providers.volkswagen.model": volkswagen_model,
        package_name + ".energy": energy,
        package_name + ".energy.assignment_store": assignments,
        package_name + ".const": domain,
    }
    with patch.dict(sys.modules, modules):
        model_path = ROOT / "providers/easee/model.py"
        model_spec = importlib.util.spec_from_file_location(package_name + ".providers.easee.model", model_path)
        model = importlib.util.module_from_spec(model_spec)
        model_spec.loader.exec_module(model)
        sys.modules[package_name + ".providers.easee.model"] = model
        path = ROOT / "providers/easee/entities.py"
        spec = importlib.util.spec_from_file_location(package_name + ".providers.easee.entities", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


class PlanCoordinator:
    def __init__(self):
        self.data = types.SimpleNamespace(details=[])
        self.last_update_success = True
        self.listeners = []

    def async_add_listener(self, callback):
        self.listeners.append(callback)
        return lambda: self.listeners.remove(callback)

    def publish(self, details):
        self.data = types.SimpleNamespace(details=details)
        for callback in tuple(self.listeners):
            callback()


class ConnectionEntityTests(unittest.IsolatedAsyncioTestCase):
    def make_status_sensor(self, status, quality):
        hass = types.SimpleNamespace(data={})
        entry = types.SimpleNamespace(entry_id="charger-a", unique_id="charger-a",
                                      data={"nickname": "Synthetic"})
        reading = (types.SimpleNamespace(value=status,
                                         observed_at=datetime(2027, 1, 1, tzinfo=timezone.utc))
                   if status is not None else None)
        data = types.SimpleNamespace(readings={"status": reading} if reading else {},
                                     status_quality=lambda: quality,
                                     source_reason_for=lambda key: (
                                         "missing" if status is None else "observed"))
        coordinator = types.SimpleNamespace(entry=entry, data=data, hass=hass)
        return load_module(hass).ChargerSensor(coordinator, "status")

    async def test_offline_quality_overrides_a_retained_normal_status(self):
        sensor = self.make_status_sensor("awaiting_authorization", "offline")
        self.assertEqual(sensor.native_value, "offline")
        self.assertTrue(sensor.available)
        self.assertEqual(sensor.extra_state_attributes["data_quality"], "offline")

    async def test_missing_status_is_published_as_unknown_with_attributes(self):
        sensor = self.make_status_sensor(None, "missing")
        published_state = ({"state": sensor.native_value,
                            "attributes": sensor.extra_state_attributes}
                           if sensor.available else None)
        self.assertIsNotNone(published_state)
        self.assertEqual(published_state["state"], "unknown")
        self.assertEqual(published_state["attributes"]["data_quality"], "missing")
        self.assertIn("unknown", sensor._attr_options)

    async def test_confirmed_source_loss_remains_unavailable(self):
        sensor = self.make_status_sensor(None, "unavailable")
        self.assertIsNone(sensor.native_value)
        self.assertFalse(sensor.available)

    async def test_plugged_sensor_keeps_source_scoped_last_known_status_without_age_limit(self):
        hass = types.SimpleNamespace(
            data={},
            assignment_store=types.SimpleNamespace(
                assignment=lambda _charger: types.SimpleNamespace(vehicle_id="guest", generation=2)),
            config_entries=types.SimpleNamespace(async_entries=lambda _domain: []),
        )
        entry = types.SimpleNamespace(entry_id="charger-a", unique_id="charger-a",
                                      data={"nickname": "Synthetic"})
        aged_snapshot = types.SimpleNamespace(
            pilot_required=True,
            confirmed_disconnected=lambda now=None: False,
            signal=lambda key, now=None: None,
            value=lambda key, now=None: None,
        )
        coordinator = types.SimpleNamespace(
            entry=entry, data=aged_snapshot, hass=hass,
            last_known_connection={"state": "connected", "source_entities": {
                "status": "sensor.status", "pilot": "sensor.pilot"}},
        )
        sensor = load_module(hass).ChargerSignal(coordinator, "plugged")
        self.assertTrue(sensor.is_on)

        # A newer explicit disconnect still overrides the retained display value.
        disconnected_snapshot = types.SimpleNamespace(
            pilot_required=True,
            confirmed_disconnected=lambda now=None: True,
            signal=lambda key, now=None: False if key == "plugged" else None,
            value=lambda key, now=None: "disconnected" if key == "status" else None,
        )
        coordinator.data = disconnected_snapshot
        self.assertFalse(sensor.is_on)

        # No retained observation on cold start remains unknown.
        coordinator.data = aged_snapshot
        coordinator.last_known_connection = {"state": "unknown"}
        self.assertIsNone(sensor.is_on)

    async def test_plan_only_update_publishes_connection_and_expired_goal_publishes_unknown(self):
        assignment = types.SimpleNamespace(vehicle_id="vehicle-a", generation=3)
        hass = types.SimpleNamespace(data={}, assignment_store=types.SimpleNamespace(
            assignment=lambda _: assignment), config_entries=None)
        plan = PlanCoordinator()
        charger_entry = types.SimpleNamespace(entry_id="charger-a", unique_id="charger-a",
                                              data={"nickname": "Synthetic"})
        plan_entry = types.SimpleNamespace(data={"provider": "ev_advisory"}, runtime_data=plan)
        hass.config_entries = types.SimpleNamespace(async_entries=lambda _: [charger_entry, plan_entry])
        charger_coordinator = types.SimpleNamespace(entry=charger_entry, data=None, hass=hass)
        entity = load_module(hass).ChargerSignal(charger_coordinator, "plugged")

        await entity.async_added_to_hass()
        initial_writes = entity.state_writes
        self.assertIsNone(entity.is_on)
        matched = {"charger_id": "charger-a", "connection_state": "connected",
                   "assignment_id": "vehicle-a", "assignment_generation": 3,
                   "current_assignment_id": "vehicle-a", "current_assignment_generation": 3,
                   "confirmed_at": "2027-01-15T00:00:00+00:00", "status": "manual_estimate"}
        plan.publish([matched])
        self.assertEqual(entity.state_writes, initial_writes + 1)
        self.assertTrue(entity.is_on)
        assignment.generation = 4
        entity.async_write_ha_state()
        self.assertIsNone(entity.is_on)
        expired = {**matched, "status": "confirmation_expired", "connection_state": None}
        plan.publish([expired])
        self.assertIsNone(entity.is_on)
        await entity.async_will_remove_from_hass()

    async def test_fresh_live_connection_overrides_stale_plan_disconnection(self):
        assignment = types.SimpleNamespace(vehicle_id="vehicle-a", generation=3)
        hass = types.SimpleNamespace(data={}, assignment_store=types.SimpleNamespace(
            assignment=lambda _: assignment), config_entries=None)
        plan = PlanCoordinator()
        charger_entry = types.SimpleNamespace(entry_id="charger-a", unique_id="charger-a",
                                              data={"nickname": "Synthetic"})
        plan_entry = types.SimpleNamespace(data={"provider": "ev_advisory"}, runtime_data=plan)
        hass.config_entries = types.SimpleNamespace(async_entries=lambda _: [charger_entry, plan_entry])
        snapshot = types.SimpleNamespace(
            pilot_required=True,
            confirmed_disconnected=lambda now=None: False,
            signal=lambda key, now=None: True if key == "plugged" else None,
            value=lambda key, now=None: "awaiting_start" if key == "status" else None,
        )
        charger_coordinator = types.SimpleNamespace(entry=charger_entry, data=snapshot, hass=hass)
        entity = load_module(hass).ChargerSignal(charger_coordinator, "plugged")
        plan.publish([{"charger_id": "charger-a", "connection_state": "disconnected",
                       "assignment_id": "vehicle-a", "assignment_generation": 3,
                       "current_assignment_id": "vehicle-a", "current_assignment_generation": 3}])

        self.assertTrue(entity.is_on)

    async def test_unloading_plan_recalculates_from_remaining_evidence_and_rebinds(self):
        assignment = types.SimpleNamespace(vehicle_id="vehicle-a", generation=3)
        hass = types.SimpleNamespace(data={}, assignment_store=types.SimpleNamespace(
            assignment=lambda _: assignment), config_entries=None)
        plan = PlanCoordinator()
        charger_entry = types.SimpleNamespace(entry_id="charger-a", unique_id="charger-a",
                                              data={"nickname": "Synthetic"})
        plan_entry = types.SimpleNamespace(data={"provider": "ev_advisory"}, runtime_data=plan)
        hass.config_entries = types.SimpleNamespace(async_entries=lambda _: [charger_entry, plan_entry])
        charger_coordinator = types.SimpleNamespace(entry=charger_entry, data=None, hass=hass)
        entity = load_module(hass).ChargerSignal(charger_coordinator, "plugged")

        await entity.async_added_to_hass()
        matched = {"charger_id": "charger-a", "connection_state": "connected",
                   "assignment_id": "vehicle-a", "assignment_generation": 3,
                   "current_assignment_id": "vehicle-a", "current_assignment_generation": 3,
                   "confirmed_at": "2027-01-15T00:00:00+00:00", "status": "manual_estimate"}
        plan.publish([matched])
        self.assertTrue(entity.is_on)
        writes_before_unload = entity.state_writes

        entity._handle_plan_unloaded(plan)
        self.assertEqual(entity.state_writes, writes_before_unload + 1)
        self.assertIsNone(entity.is_on)  # No Easee observation remains to support connected.
        self.assertEqual(plan.listeners, [])
        entity._attach_plan_listener()
        self.assertEqual(plan.listeners, [])

        reloaded_plan = PlanCoordinator()
        plan_entry.runtime_data = reloaded_plan
        entity._attach_plan_listener()
        self.assertEqual(len(reloaded_plan.listeners), 1)
        self.assertIsNone(entity.is_on)
        reloaded_plan.publish([matched])
        self.assertTrue(entity.is_on)
        await entity.async_will_remove_from_hass()
        self.assertEqual(reloaded_plan.listeners, [])


if __name__ == "__main__":
    unittest.main()
