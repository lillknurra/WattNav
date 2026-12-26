"""Charger device sensors, separate from vehicle telemetry and identity."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfEnergy, UnitOfPower, UnitOfElectricCurrent
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DOMAIN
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
        return assignment_state(self.hass.config_entries.async_entries(DOMAIN), self.coordinator.entry)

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
