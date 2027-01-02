"""WattNav: standalone, owner-configured, opt-in energy integration."""
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url, remove_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, PLATFORMS
from .coordinator import (EnergyCoordinator, StellantisCoordinator, EaseeCoordinator,
                          EqualizerCoordinator, EnergyResourceCoordinator, EVAdvisoryCoordinator)
from .energy.assignment_store import get_assignment_store
from .dashboard import async_register_dashboard_command
from .frontend import register_dashboard_resource, unregister_dashboard_resource
from .energy.frontend_services import async_register_frontend_services

_STATIC_URL = "/wattnav"
_DASHBOARD_JS = f"{_STATIC_URL}/dashboard-strategy.js?v=0.4.2"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await get_assignment_store(hass).async_load()
    coordinator = {"stellantis": StellantisCoordinator, "easee": EaseeCoordinator,
                   "equalizer": EqualizerCoordinator, "ev_advisory": EVAdvisoryCoordinator,
                   "solar": EnergyResourceCoordinator, "battery": EnergyResourceCoordinator,
                   "household_load": EnergyResourceCoordinator}.get(
        entry.data.get("provider"), EnergyCoordinator)(hass, entry)
    try:
        await coordinator.async_config_entry_first_refresh()
        entry.runtime_data = coordinator
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        if entry.data.get("provider") == "ev_advisory":
            for entities in hass.data.get(f"{DOMAIN}.charger_signal_entities", {}).values():
                for entity in entities:
                    entity._attach_plan_listener()
                    entity.async_write_ha_state()
        register_dashboard_resource(hass, entry.entry_id, _DASHBOARD_JS, add_extra_js_url)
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
        if entry.data.get("provider") == "ev_advisory":
            for entities in hass.data.get(f"{DOMAIN}.charger_signal_entities", {}).values():
                for entity in entities:
                    entity._handle_plan_unloaded(entry.runtime_data)
        await entry.runtime_data.close()
        unregister_dashboard_resource(hass, entry.entry_id, _DASHBOARD_JS, remove_extra_js_url)
    return unloaded


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Serve the packaged frontend strategy and register its authenticated API."""
    await hass.http.async_register_static_paths([StaticPathConfig(
        _STATIC_URL, str(Path(__file__).parent / "www"), False
    )])
    async_register_dashboard_command(hass)
    async_register_frontend_services(hass)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    if entry.data.get("provider") == "ev_advisory":
        hass.data.get("wattnav_ev_confirmations", {}).pop(entry.entry_id, None)
        hass.data.get("wattnav_ev_connection_pauses", {}).pop(entry.entry_id, None)
    elif entry.data.get("provider") == "easee":
        hass.data.get("wattnav_easee_disconnect_observations", {}).pop(entry.entry_id, None)
