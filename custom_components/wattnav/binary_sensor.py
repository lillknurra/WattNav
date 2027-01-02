"""Plug, charging and conservative data-quality signals."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.entity import EntityCategory
from .entity import EnergyEntity, setup_discovered_entities, reconcile_configured_entities
from .providers.sources import effective_sources
from .providers.volkswagen.model import telemetry_available


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    if entry.data.get("provider") in {"equalizer", "ev_advisory", "solar", "battery", "household_load"}:
        return
    if entry.data.get("provider") == "easee":
        from .providers.easee.entities import ChargerSignal
        async_add_entities([ChargerSignal(c, key) for key in ("plugged", "charging")])
        return
    if entry.data.get("provider") == "stellantis":
        reconcile_configured_entities(hass, entry, "binary_sensor", {"charging", "plugged"},
                                      effective_sources(entry).keys() & c.capabilities)
    diagnostics = [Signal(c, "soc_fresh", "Battery data confirmed fresh", None, True)]
    if entry.data.get("provider") != "stellantis":
        diagnostics.append(Signal(c, "request_detected", "Data request detected", None, True))
    async_add_entities(diagnostics)

    setup_discovered_entities(
        hass, entry, async_add_entities, "binary_sensor",
        {
            "charging": lambda: Signal(c, "charging", "Charging", BinarySensorDeviceClass.BATTERY_CHARGING),
            "plugged": lambda: Signal(c, "plugged", "Cable connected", BinarySensorDeviceClass.PLUG),
        },
        {"charging", "plugged"},
    )


class Signal(EnergyEntity, BinarySensorEntity):
    def __init__(self, c, key, name, device_class, diagnostic=False):
        super().__init__(c, key, name)
        self._attr_device_class = device_class
        if diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        if not super().available or self.coordinator.data is None:
            return False
        if self.key == "soc_fresh":
            return True
        if self.key == "request_detected":
            return self.coordinator.data.request_detected is not None
        return telemetry_available(self.coordinator.data, self.key)

    @property
    def is_on(self):
        d = self.coordinator.data
        if d is None:
            return None
        if self.key == "request_detected":
            return d.request_detected
        if self.key == "soc_fresh":
            soc = d.readings.get("soc")
            return bool(soc and soc.quality() == "fresh" and d.status == "data_received")
        return self.reading.value if self.reading and not self.reading.ambiguous else None

    @property
    def extra_state_attributes(self):
        r = self.reading
        return {} if r is None else {
            "measured_at": r.measured_at.isoformat() if r.measured_at else None,
            "timestamp_source": r.source,
            "observed_at": r.observed_at.isoformat() if r.observed_at else None,
            "dataset_time": (
                self.coordinator.data.dataset_time.isoformat()
                if self.coordinator.data.dataset_time and r.source != "ha_observation" else None
            ),
            "data_quality": r.quality(),
        }
