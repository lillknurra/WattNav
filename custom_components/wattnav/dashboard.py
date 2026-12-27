"""Authenticated Home Assistant dashboard-strategy data adapter."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .dashboard_generator import render

_PLANNING_IDS = {
    "status": ("sensor", "ev_advisory_status"),
    "network_import": ("sensor", "ev_advisory_network_import"),
    "actual_ev_power": ("sensor", "ev_advisory_actual_ev_power"),
    "coverage": ("sensor", "ev_advisory_price_coverage"),
    "budget": ("number", "ev_advisory_site_budget"),
    "horizon": ("select", "ev_advisory_planning_horizon"),
    "plan": ("sensor", "ev_advisory_status"),
    "energy": ("sensor", "ev_advisory_energy"),
    "cost": ("sensor", "ev_advisory_cost"),
}
_CHARGER_SUFFIXES = {
    "assignment": ("select", "entry_assignment"),
    # The assignment sensor exposes the stable manual/guest/unknown state.
    "assignment_status": ("sensor", "unique_assignment"),
    "charger_status": ("sensor", "unique_status"),
    "charger_power": ("sensor", "unique_power_kw"),
    "connected": ("binary_sensor", "unique_plugged"),
    "assigned_soc": ("sensor", "unique_assigned_vehicle_soc"),
    "target": ("number", "entry_target_pct"),
    "strategy": ("select", "entry_strategy_control"),
    "deadline": ("datetime", "entry_departure"),
    "confirm": ("button", "entry_confirm"),
    "save_profile": ("button", "entry_save_profile"),
    "remove_goal": ("button", "entry_remove"),
    "capacity": ("number", "entry_capacity_kwh"),
    "efficiency": ("number", "entry_efficiency_pct"),
    "max_power": ("number", "entry_max_kw"),
    "manual_soc": ("number", "entry_manual_soc"),
    "charger_limit": ("number", "entry_simulation_power_cap"),
    "guest_mode": ("select", "entry_guest_mode_control"),
    "guest_amount": ("number", "entry_guest_amount"),
}


def _lookup(registry, domain, unique_id):
    """Resolve by integration platform and stable unique_id, never by label."""
    entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
    if entity_id is None:
        return None
    record = registry.async_get(entity_id)
    if record is None or record.disabled_by is not None:
        return None
    return entity_id


def _entry_entity(registry, entry, domain, identity):
    if identity.startswith("entry_"):
        unique_id = f"{entry.entry_id}_{identity.removeprefix('entry_')}"
    else:
        unique_id = f"{entry.unique_id}_{identity.removeprefix('unique_')}"
    return _lookup(registry, domain, unique_id)


def build_dashboard_data(entries, registry, language="sv"):
    """Build a minimal per-entry entity map from HA registry identities."""
    if language not in {"sv", "en"}:
        language = "en"
    active = [entry for entry in entries if entry.domain == DOMAIN
              and not getattr(entry, "disabled_by", None)]
    planning_entry = next((entry for entry in active
                           if entry.data.get("provider") == "ev_advisory"), None)
    planning = None
    if planning_entry:
        planning = {}
        for key, (domain, identity) in _PLANNING_IDS.items():
            unique_id = (identity.removeprefix("ev_advisory_")
                         if identity.startswith("ev_advisory_") else identity)
            value = _lookup(registry, domain, f"{planning_entry.unique_id}_{unique_id}")
            if value is not None:
                planning[key] = value
        if set(planning) != set(_PLANNING_IDS):
            planning = None

    chargers = []
    incomplete = []
    diagnostics = []
    for entry in active:
        if entry.data.get("provider") != "easee":
            continue
        values = {"title": entry.title, "charger_id": entry.entry_id}
        for key, (domain, identity) in _CHARGER_SUFFIXES.items():
            value = _entry_entity(registry, entry, domain, identity)
            if value is not None:
                values[key] = value
        if set(values) >= set(_CHARGER_SUFFIXES) | {"title", "charger_id"}:
            values["diagnostics"] = [
                {"entity": entity_id, "name": label}
                for key, label in (("source_quality", "Source quality"),
                                   ("checked_at", "Last observation"),
                                   ("equalizer_limit_a", "Reported current limit"))
                if (entity_id := _lookup(
                    registry,
                    "sensor",
                    f"{entry.unique_id}_{key}",
                )) is not None
            ]
            chargers.append(values)
        else:
            incomplete.append(entry.title)

    lastvakt = {}
    for entry in active:
        if entry.data.get("provider") != "equalizer":
            continue
        for key, label in (("current_l1", "L1"), ("current_l2", "L2"),
                           ("current_l3", "L3"), ("import_kw", "Import"),
                           ("export_kw", "Export")):
            entity_id = _lookup(registry, "sensor", f"{entry.unique_id}_{key}")
            if entity_id:
                lastvakt[key] = {"entity": entity_id, "name": label}
        for key, label in (("source_quality", "Source quality"),
                           ("checked_at", "Last observation"),
                           ("max_current_a", "Reported current limit")):
            entity_id = _lookup(registry, "sensor", f"{entry.unique_id}_{key}")
            if entity_id:
                diagnostics.append({"entity": entity_id, "name": f"{entry.title} · {label}"})

    if planning_entry:
        for key, label in (("status", "Plan status"), ("price_coverage", "Price coverage"),
                           ("checked", "Last calculation")):
            entity_id = _lookup(registry, "sensor", f"{planning_entry.unique_id}_{key}")
            if entity_id:
                diagnostics.append({"entity": entity_id, "name": label})

    return {"language": language, "planning": planning, "chargers": chargers,
            "incomplete_chargers": incomplete, "lastvakt": lastvakt,
            "diagnostics": diagnostics}


def async_register_dashboard_command(hass):
    """Register a normal authenticated WebSocket command returning IDs only."""
    if hass.data.setdefault(f"{DOMAIN}_dashboard_ws_registered", False):
        return

    @websocket_api.websocket_command({
        vol.Required("type"): "wattnav/dashboard/config",
        vol.Optional("language", default="en"): vol.In({"en", "sv"}),
    })
    @websocket_api.async_response
    async def dashboard_config(_hass, connection, msg):
        registry = er.async_get(hass)
        data = build_dashboard_data(
            hass.config_entries.async_entries(DOMAIN), registry, msg["language"]
        )
        connection.send_result(msg["id"], render(data))

    websocket_api.async_register_command(hass, dashboard_config)
    hass.data[f"{DOMAIN}_dashboard_ws_registered"] = True
