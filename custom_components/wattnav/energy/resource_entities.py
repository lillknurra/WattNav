"""Entities for explicitly mapped Home Assistant energy sources."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfPower
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import DOMAIN


RESOURCE_ENTITY_SPECS = {
    "solar": {"pv_power": (SensorDeviceClass.POWER, UnitOfPower.KILO_WATT, "pv_power")},
    "battery": {
        "soc": (SensorDeviceClass.BATTERY, PERCENTAGE, "battery_soc"),
        "battery_power": (SensorDeviceClass.POWER, UnitOfPower.KILO_WATT, "battery_power"),
    },
    "household_load": {
        "house_load": (SensorDeviceClass.POWER, UnitOfPower.KILO_WATT, "house_load"),
    },
}


def resource_entities(coordinator, entry):
    """Create only entities backed by a configured source mapping."""
    provider = entry.data["provider"]
    return [ResourceSensor(coordinator, entry, key, *spec)
            for key, spec in RESOURCE_ENTITY_SPECS[provider].items()
            if key in entry.data.get("sources", {})]


class ResourceSensor(CoordinatorEntity, SensorEntity):
    """Expose normalized value and keep source/HA timestamps distinct."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key, device_class, unit, translation_key):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_translation_key = translation_key
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.data.get("nickname") or entry.title,
            manufacturer="WattNav",
            model=entry.data["provider"].replace("_", " ").title(),
        )

    @property
    def native_value(self):
        reading = (self.coordinator.data or {}).get(self.key)
        return reading.value if reading else None

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        reading = (self.coordinator.data or {}).get(self.key)
        if reading is None:
            return {"data_quality": "missing"}
        return {
            "source_measured_at": reading.measured_at.isoformat() if reading.measured_at else None,
            "ha_observed_at": reading.observed_at.isoformat() if reading.observed_at else None,
            "timestamp_kind": reading.timestamp_kind.value,
            "data_quality": reading.reason or "measurement_time_known",
        }
