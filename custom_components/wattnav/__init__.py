"""WattNav: standalone, opt-in and read-only."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import PLATFORMS
from .coordinator import EnergyCoordinator, StellantisCoordinator, EaseeCoordinator, EqualizerCoordinator, EVAdvisoryCoordinator
from .energy.assignment_store import get_assignment_store


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await get_assignment_store(hass).async_load()
    coordinator = {"stellantis": StellantisCoordinator, "easee": EaseeCoordinator,
                   "equalizer": EqualizerCoordinator, "ev_advisory": EVAdvisoryCoordinator}.get(
        entry.data.get("provider"), EnergyCoordinator)(hass, entry)
    try:
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        for entities in hass.data.get("wattnav.control_entities", {}).values():
            for entity in entities:
                entity.async_write_ha_state()
    except BaseException:
        await coordinator.close()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.close()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    if entry.data.get("provider") == "ev_advisory":
        hass.data.get("wattnav_ev_confirmations", {}).pop(entry.entry_id, None)
