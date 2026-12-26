"""WattNav: standalone, opt-in and read-only in v0.1.6."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_registry import RegistryEntryDisabler

from .const import DOMAIN, PLATFORMS
from .coordinator import EnergyCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = EnergyCoordinator(hass, entry)
    try:
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        registry = er.async_get(hass)
        for domain, key in (("binary_sensor", "plugged"), ("sensor", "range_km")):
            entity_id = registry.async_get_entity_id(
                domain, DOMAIN, f"{entry.unique_id}_{key}"
            )
            if entity_id:
                registry.async_update_entity(
                    entity_id, disabled_by=EntityRegistryEntryDisabler.INTEGRATION
                )
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        await coordinator.close()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.close()
    return unloaded
