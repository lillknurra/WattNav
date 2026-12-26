"""Shared device and entity metadata."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN, PORTAL


class EnergyEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key, name):
        super().__init__(coordinator)
        entry = coordinator.entry
        self.key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_translation_key = key
        is_stellantis = entry.data.get("provider") == "stellantis"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name=entry.data.get("nickname") or ("Peugeot" if is_stellantis else "Volkswagen"),
            manufacturer="Stellantis" if is_stellantis else "Volkswagen",
            **({} if is_stellantis else {"configuration_url": PORTAL}),
        )

    @property
    def reading(self):
        return self.coordinator.data.readings.get(self.key) if self.coordinator.data else None


def setup_discovered_entities(hass, entry, async_add_entities, domain, factories, legacy_keys):
    """Discover once per loaded entry; retain stable registry identity on reload.

    Legacy placeholders are disabled only once real data has arrived. Explicit
    user disables are preserved. Previously observed capabilities stay enabled
    when a subsequent dataset temporarily omits their values.
    """
    coordinator = entry.runtime_data
    registry = er.async_get(hass)
    added = set()

    def discover():
        supported = coordinator.capabilities & factories.keys()
        pending = []
        for key in sorted(supported - added):
            entity_id = registry.async_get_entity_id(domain, DOMAIN, f"{entry.unique_id}_{key}")
            registered = registry.async_get(entity_id) if entity_id else None
            if registered and registered.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
                registry.async_update_entity(entity_id, disabled_by=None)
            added.add(key)
            pending.append(factories[key]())
        if pending:
            async_add_entities(pending)
        if coordinator.data and coordinator.data.status == "data_received":
            for key in legacy_keys - supported:
                entity_id = registry.async_get_entity_id(domain, DOMAIN, f"{entry.unique_id}_{key}")
                registered = registry.async_get(entity_id) if entity_id else None
                if registered and registered.disabled_by is None:
                    registry.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION)

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))


def reconcile_configured_entities(hass, entry, domain, possible, selected):
    """Hide deliberately removed optional sources, but keep registry identities.

    Restore only entities disabled by the integration, never user-disabled ones.
    """
    registry = er.async_get(hass)
    for key in possible:
        entity_id = registry.async_get_entity_id(domain, DOMAIN, f"{entry.unique_id}_{key}")
        registered = registry.async_get(entity_id) if entity_id else None
        if registered is None:
            continue
        if key not in selected and registered.disabled_by is None:
            registry.async_update_entity(entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION)
        elif key in selected and registered.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
            registry.async_update_entity(entity_id, disabled_by=None)
