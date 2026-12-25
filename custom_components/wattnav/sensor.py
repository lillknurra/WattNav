"""Only essential vehicle sensors; no vehicle location or raw exports."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfLength
from homeassistant.helpers.entity import EntityCategory

from .entity import EnergyEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    async_add_entities([
        TelemetrySensor(c, "soc", "Battery level", SensorDeviceClass.BATTERY, PERCENTAGE),
        TelemetrySensor(c, "range_km", "Electric range", SensorDeviceClass.DISTANCE, UnitOfLength.KILOMETERS),
        DiagnosticSensor(c, "request_status", "Data request status"),
        DiagnosticSensor(c, "soc_quality", "Battery data quality"),
        DiagnosticSensor(c, "soc_measured_at", "Battery data timestamp", SensorDeviceClass.TIMESTAMP),
        DiagnosticSensor(c, "last_checked", "Last portal check", SensorDeviceClass.TIMESTAMP),
        DiagnosticSensor(c, "dataset_time", "Latest dataset timestamp", SensorDeviceClass.TIMESTAMP),
    ])


class TelemetrySensor(EnergyEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, c, key, name, device_class, unit):
        super().__init__(c, key, name)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit

    @property
    def available(self):
        return super().available and self.reading is not None and self.reading.value is not None and not self.reading.ambiguous

    @property
    def native_value(self):
        return self.reading.value if self.reading and not self.reading.ambiguous else None

    @property
    def extra_state_attributes(self):
        r = self.reading
        return {} if r is None else {
            "measured_at": r.measured_at.isoformat() if r.measured_at else None,
            "timestamp_source": r.source,
            "data_quality": r.quality(),
        }


class DiagnosticSensor(EnergyEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, c, key, name, device_class=None):
        super().__init__(c, key, name)
        self._attr_device_class = device_class

    @property
    def native_value(self):
        d = self.coordinator.data
        if d is None:
            return None
        if self.key == "request_status":
            return d.status
        soc = d.readings.get("soc")
        if self.key == "soc_quality":
            return soc.quality() if soc else "missing"
        if self.key == "soc_measured_at":
            return soc.measured_at if soc else None
        if self.key == "last_checked":
            return d.checked_at
        if self.key == "dataset_time":
            return d.dataset_time
        return None
