"""Only essential vehicle sensors; no vehicle location or raw exports."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfLength, UnitOfPower, UnitOfEnergy, UnitOfTime
from homeassistant.helpers.entity import EntityCategory

from .entity import EnergyEntity, setup_discovered_entities
from .providers.volkswagen.model import telemetry_available


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    async_add_entities([
        DiagnosticSensor(c, "request_status", "Data request status"),
        DiagnosticSensor(c, "soc_quality", "Battery data quality"),
        DiagnosticSensor(c, "soc_measured_at", "Battery data timestamp", SensorDeviceClass.TIMESTAMP),
        DiagnosticSensor(c, "last_checked", "Last portal check", SensorDeviceClass.TIMESTAMP),
        DiagnosticSensor(c, "dataset_time", "Latest dataset timestamp", SensorDeviceClass.TIMESTAMP),
    ])

    specs = {
        "soc": ("Battery level", SensorDeviceClass.BATTERY, PERCENTAGE, True, False),
        "range_km": ("Electric range", SensorDeviceClass.DISTANCE, UnitOfLength.KILOMETERS, True, False),
        "target_soc": ("Vehicle charge limit", None, PERCENTAGE, False, False),
        "remaining_charge_minutes": ("Remaining charging time", SensorDeviceClass.DURATION, UnitOfTime.MINUTES, False, False),
        "charge_power_kw": ("Vehicle charging power", SensorDeviceClass.POWER, UnitOfPower.KILO_WATT, True, False),
        "charge_energy_kwh": ("Vehicle charged energy", SensorDeviceClass.ENERGY, UnitOfEnergy.KILO_WATT_HOUR, False, False),
        "charge_type": ("Charge type", None, None, False, False),
        "max_charge_current_ac": ("AC charge current setting", None, None, False, False),
        "charge_mode": ("Charge mode", None, None, False, True),
        "charging_scenario": ("Charging scenario", None, None, False, True),
        "charge_error_code": ("Charging error code", None, None, False, True),
    }
    setup_discovered_entities(
        hass, entry, async_add_entities, "sensor",
        {key: lambda key=key, spec=spec: TelemetrySensor(c, key, *spec)
         for key, spec in specs.items()},
        {"soc", "range_km"},
    )


class TelemetrySensor(EnergyEntity, SensorEntity):
    def __init__(self, c, key, name, device_class, unit, measurement, diagnostic):
        super().__init__(c, key, name)
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        if measurement:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        return super().available and telemetry_available(self.coordinator.data, self.key)

    @property
    def native_value(self):
        return self.reading.value if self.reading and not self.reading.ambiguous else None

    @property
    def extra_state_attributes(self):
        r = self.reading
        return {} if r is None else {
            "measured_at": r.measured_at.isoformat() if r.measured_at else None,
            "timestamp_source": r.source,
            "dataset_time": self.coordinator.data.dataset_time.isoformat() if self.coordinator.data.dataset_time else None,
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
