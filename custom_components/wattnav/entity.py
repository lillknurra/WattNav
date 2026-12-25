"""Shared device and entity metadata."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN, PORTAL


class EnergyEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, name):
        super().__init__(coordinator)
        entry = coordinator.entry
        self.key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_name = name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.data.get("nickname") or "Volkswagen",
            manufacturer="Volkswagen",
            configuration_url=PORTAL,
        )

    @property
    def reading(self):
        return self.coordinator.data.readings.get(self.key) if self.coordinator.data else None
