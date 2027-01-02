"""Only essential vehicle sensors; no vehicle location or raw exports."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfLength, UnitOfPower, UnitOfEnergy, UnitOfTime
from homeassistant.helpers.entity import EntityCategory

from .entity import EnergyEntity, setup_discovered_entities, reconcile_configured_entities
from .providers.sources import effective_sources
from .providers.volkswagen.model import telemetry_available

_ENUM_OPTIONS = {'soc_quality': ['missing',
                 'unknown_timestamp',
                 'invalid_timestamp',
                 'estimated_timestamp',
                 'stale',
                 'fresh',
                 'ambiguous'],
 'charge_type': ['off', 'ac', 'dc'],
 'max_charge_current_ac': ['maximum', 'reduced'],
 'charge_mode': ['immediately_stopped',
                 'immediately_default',
                 'immediately_profile',
                 'extended_profile',
                 'extended_stopped'],
 'charging_scenario': ['off',
                       'charging_to_departure_time_finished',
                       'immediately_charging_finished',
                       'optimised_charging_finished',
                       'charging_to_departure_time_active',
                       'immediately_charging_active',
                       'optimised_charging_active'],
 'source_status': ['data_received', 'waiting_for_data'],
 'request_status': ['data_received',
                    'waiting_for_data',
                    'not_checked',
                    'request_not_detected',
                    'consent_required',
                    'no_supported_fields']}


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    if entry.data.get("provider") in {"solar", "battery", "household_load"}:
        from .energy.resource_entities import resource_entities
        async_add_entities(resource_entities(c, entry))
        return
    if entry.data.get("provider") == "ev_advisory":
        from .energy.ev_entities import EVPlanSensor
        async_add_entities([EVPlanSensor(c, key) for key in (
            "status", "network_import", "actual_ev_power", "energy", "cost", "checked", "price_coverage")])
        return
    if entry.data.get("provider") == "easee":
        from .providers.easee.entities import AssignedVehicleSoc, ChargerSensor, ChargerControlSensor
        keys = ["status", "power_kw", "assignment", "checked_at", "source_quality",
                "connection_diagnosis"]
        optional = {"session_kwh", "equalizer_limit_a"}
        selected = optional & effective_sources(entry).keys()
        reconcile_configured_entities(hass, entry, "sensor", optional, selected)
        keys.extend(sorted(selected))
        async_add_entities([ChargerSensor(c, key) for key in keys]
                           + [ChargerControlSensor(c), AssignedVehicleSoc(c)])
        return
    if entry.data.get("provider") == "equalizer":
        from .providers.equalizer.entities import EqualizerSensor
        from .providers.equalizer.model import output_keys, SOURCE_KEYS
        selected = output_keys(effective_sources(entry))
        reconcile_configured_entities(hass, entry, "sensor", output_keys(SOURCE_KEYS), selected)
        keys = selected | {"checked_at", "source_quality"}
        async_add_entities([EqualizerSensor(c, key) for key in sorted(keys)])
        return
    is_stellantis = entry.data.get("provider") == "stellantis"
    if is_stellantis:
        reconcile_configured_entities(hass, entry, "sensor", {"range_km"},
                                      effective_sources(entry).keys() & c.capabilities)
    diagnostics = [
        DiagnosticSensor(c, "soc_quality", "Battery data quality"),
        DiagnosticSensor(c, "soc_measured_at", "Battery data timestamp", SensorDeviceClass.TIMESTAMP),
        DiagnosticSensor(c, "source_checked" if is_stellantis else "last_checked", "Last check", SensorDeviceClass.TIMESTAMP),
        DiagnosticSensor(c, "source_observed" if is_stellantis else "dataset_time", "Latest source timestamp", SensorDeviceClass.TIMESTAMP),
    ]
    if not is_stellantis:
        diagnostics.append(DiagnosticSensor(c, "request_status", "Data request status"))
    else:
        diagnostics.append(DiagnosticSensor(c, "source_status", "Source status"))
    async_add_entities(diagnostics)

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
        self._attr_device_class = SensorDeviceClass.ENUM if key in _ENUM_OPTIONS else device_class
        if key in _ENUM_OPTIONS:
            self._attr_options = _ENUM_OPTIONS[key]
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
            "observed_at": r.observed_at.isoformat() if r.observed_at else None,
            "reported_at": r.reported_at.isoformat() if r.reported_at else None,
            "dataset_time": (
                self.coordinator.data.dataset_time.isoformat()
                if self.coordinator.data.dataset_time and r.source != "ha_observation" else None
            ),
            "data_quality": r.quality(),
        }


class DiagnosticSensor(EnergyEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, c, key, name, device_class=None):
        super().__init__(c, key, name)
        self._attr_device_class = SensorDeviceClass.ENUM if key in _ENUM_OPTIONS else device_class
        if key in _ENUM_OPTIONS:
            self._attr_options = _ENUM_OPTIONS[key]

    @property
    def native_value(self):
        d = self.coordinator.data
        if d is None:
            return None
        if self.key in ("request_status", "source_status"):
            return d.status
        soc = d.readings.get("soc")
        if self.key == "soc_quality":
            return soc.quality() if soc else "missing"
        if self.key == "soc_measured_at":
            return soc.measured_at if soc else None
        if self.key in ("last_checked", "source_checked"):
            return d.checked_at
        if self.key in ("dataset_time", "source_observed"):
            return d.dataset_time
        return None
