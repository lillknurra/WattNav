"""Charger device sensors, separate from vehicle telemetry and identity."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfEnergy, UnitOfPower, UnitOfElectricCurrent
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DOMAIN
from ...energy.assignment_store import get_assignment_store
from .model import STATUS_VALUES, assignment_state


class ChargerEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        entry = coordinator.entry
        self.key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_translation_key = f"easee_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.data["nickname"], manufacturer="Easee",
        )

    def assignment(self):
        store = get_assignment_store(self.hass)
        selected = store.assignment(self.coordinator.entry.entry_id).vehicle_id
        return assignment_state(self.hass.config_entries.async_entries(DOMAIN),
                                self.coordinator.entry, selected, store.snapshot())

    @property
    def extra_state_attributes(self):
        if self.key in {"assignment", "checked_at", "source_quality"}:
            return {}
        d = self.coordinator.data
        if d is None:
            return {}
        # For derived signals show all relevant observation times, never device times.
        keys = ("status", "pilot", "online") if self.key in {"plugged", "charging"} else (self.key, "status", "online")
        return {"ha_observed_at": {k: d.readings[k].observed_at.isoformat()
                                  for k in keys if k in d.readings},
                "timestamp_source": "ha_observation"}


class ChargerSensor(ChargerEntity, SensorEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        if key == "power_kw":
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif key == "equalizer_limit_a":
            self._attr_device_class = SensorDeviceClass.CURRENT
            self._attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif key == "session_kwh":
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
        elif key in {"status", "assignment", "source_quality"}:
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = {
                "status": sorted(STATUS_VALUES),
                "assignment": ["unassigned", "guest", "known", "conflict", "missing_vehicle"],
                "source_quality": ["observed", "unavailable", "offline"],
            }[key]
            if key == "source_quality":
                self._attr_entity_category = EntityCategory.DIAGNOSTIC
        elif key == "checked_at":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        if self.key == "assignment":
            return self.assignment()[0]
        d = self.coordinator.data
        if d is None:
            return None
        if self.key == "checked_at":
            return d.checked_at
        if self.key == "source_quality":
            return d.quality()
        if self.key == "status":
            return d.value("status") if d.usable() or d.value("status") == "offline" else None
        return d.signal(self.key)

    @property
    def extra_state_attributes(self):
        if self.key == "assignment":
            return {"vehicle": self.assignment()[1], "identity_confirmed": False}
        return super().extra_state_attributes

    @property
    def available(self):
        return super().available and self.native_value is not None


class ChargerSignal(ChargerEntity, BinarySensorEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self._attr_device_class = {
            "plugged": BinarySensorDeviceClass.PLUG,
            "charging": BinarySensorDeviceClass.BATTERY_CHARGING,
        }[key]

    @property
    def is_on(self):
        d = self.coordinator.data
        return d.signal(self.key) if d else None

    @property
    def available(self):
        return super().available and self.is_on is not None


class AssignedVehicleSoc(ChargerEntity, SensorEntity):
    """Fresh SOC for the manually assigned vehicle; assignment is not identity."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator):
        super().__init__(coordinator, "assigned_vehicle_soc")
        self._vehicle_remove = None

    def _vehicle_entry(self):
        from .model import vehicle_entries
        assignment = get_assignment_store(self.hass).assignment(self.coordinator.entry.entry_id)
        return vehicle_entries(self.hass.config_entries.async_entries(DOMAIN)).get(assignment.vehicle_id)

    def _reading(self):
        entry = self._vehicle_entry()
        snapshot = getattr(getattr(entry, "runtime_data", None), "data", None) if entry else None
        return snapshot.readings.get("soc") if snapshot else None

    @property
    def native_value(self):
        from datetime import datetime, timezone
        reading = self._reading()
        if reading is None or reading.quality(datetime.now(timezone.utc)) in {
                "ambiguous", "invalid_timestamp", "stale", "missing"}:
            return None
        return reading.value

    @property
    def available(self):
        return self.native_value is not None

    @property
    def extra_state_attributes(self):
        from datetime import datetime, timezone
        assignment = get_assignment_store(self.hass).assignment(self.coordinator.entry.entry_id)
        reading = self._reading()
        entry = self._vehicle_entry()
        now = datetime.now(timezone.utc)
        return {
            "wattnav_assignment_id": assignment.vehicle_id,
            "wattnav_assignment_generation": assignment.generation,
            "data_quality": reading.quality(now) if reading else "missing",
            "measured_at": reading.measured_at.isoformat() if reading and reading.measured_at else None,
            "observed_at": reading.observed_at.isoformat() if reading and reading.observed_at else None,
            "reported_at": reading.reported_at.isoformat() if reading and reading.reported_at else None,
            "timestamp_source": reading.source if reading else None,
            "manual_assignment_only": True,
            "identity_confirmed": False,
            "assigned_vehicle_available": entry is not None,
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.hass.data.setdefault(f"{DOMAIN}.assignment_soc_entities", {}).setdefault(
            self.coordinator.entry.entry_id, []).append(self)
        self._attach_vehicle_listener()

    def _handle_coordinator_update(self):
        self._attach_vehicle_listener()
        super()._handle_coordinator_update()

    async def async_will_remove_from_hass(self):
        entities = self.hass.data.get(f"{DOMAIN}.assignment_soc_entities", {}).get(
            self.coordinator.entry.entry_id, [])
        if self in entities:
            entities.remove(self)
        if self._vehicle_remove:
            self._vehicle_remove()
            self._vehicle_remove = None
        await super().async_will_remove_from_hass()

    def _attach_vehicle_listener(self):
        if self._vehicle_remove:
            self._vehicle_remove()
            self._vehicle_remove = None
        entry = self._vehicle_entry()
        coordinator = getattr(entry, "runtime_data", None) if entry else None
        if coordinator:
            self._vehicle_remove = coordinator.async_add_listener(self._handle_vehicle_update)

    def _handle_vehicle_update(self):
        self._attach_vehicle_listener()
        self.async_write_ha_state()
