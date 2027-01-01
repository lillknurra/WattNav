"""Read-only Equalizer device sensors."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfElectricCurrent, UnitOfElectricPotential, UnitOfPower
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ...const import DOMAIN


class EqualizerSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        entry = coordinator.entry
        self.key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_translation_key = f"equalizer_{key}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.unique_id)},
                                            name=entry.data["nickname"], manufacturer="Easee",
                                            model="Equalizer")
        if key in {"import_kw", "export_kw"}:
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_native_unit_of_measurement = UnitOfPower.KILO_WATT
        elif key.startswith("voltage_"):
            self._attr_device_class = SensorDeviceClass.VOLTAGE
            self._attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
        elif key.startswith("current_") or key == "max_current_a":
            self._attr_device_class = SensorDeviceClass.CURRENT
            self._attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
        if key in {"import_kw", "export_kw"} or key.startswith(("current_", "voltage_")):
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if key in {"checked_at", "source_quality", "max_current_a"}:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if key == "checked_at":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP
        elif key == "source_quality":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["observed", "stale", "unavailable", "offline"]

    @property
    def native_value(self):
        d = self.coordinator.data
        if d is None:
            return None
        if self.key == "checked_at":
            return d.checked_at
        if self.key == "source_quality":
            return d.quality()
        return d.signal(self.key)

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data
        r = d.readings.get(self.key) if d else None
        if d is None or self.key in {"checked_at", "source_quality"}:
            return {}
        attrs = {
            "data_quality": d.quality_for(self.key),
            "source_reason": d.source_reason_for(self.key),
        }
        if r is not None:
            attrs.update({"ha_observed_at": r.observed_at.isoformat(),
                          "timestamp_source": "ha_observation"})
        return attrs
