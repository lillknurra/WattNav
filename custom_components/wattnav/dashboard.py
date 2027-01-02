"""Authenticated Home Assistant dashboard-strategy data adapter."""
from __future__ import annotations

from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import entity_registry as er
from probatio import In, Optional, Required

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
    "control_state": ("sensor", "unique_control_state"),
    "charger_power": ("sensor", "unique_power_kw"),
    "session_energy": ("sensor", "unique_session_kwh"),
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


def _can_read(user, entity_id):
    """Use HA's per-entity read policy; unavailable auth context fails closed."""
    permissions = getattr(user, "permissions", None) if user is not None else None
    check_entity = getattr(permissions, "check_entity", None)
    if not callable(check_entity):
        return False
    try:
        return check_entity(entity_id, POLICY_READ) is True
    except Exception:
        return False


def _lookup(registry, domain, unique_id, user, config_entry_id=None):
    """Resolve by integration platform and stable unique_id, never by label."""
    entity_id = registry.async_get_entity_id(domain, DOMAIN, unique_id)
    if entity_id is None:
        return None
    record = registry.async_get(entity_id)
    if (record is None or record.disabled_by is not None
            or (config_entry_id is not None and record.config_entry_id != config_entry_id)
            or not _can_read(user, entity_id)):
        return None
    return entity_id


def _entry_entity(registry, entry, domain, identity, user):
    if identity.startswith("entry_"):
        unique_id = f"{entry.entry_id}_{identity.removeprefix('entry_')}"
    else:
        unique_id = f"{entry.unique_id}_{identity.removeprefix('unique_')}"
    return _lookup(registry, domain, unique_id, user, entry.entry_id)


def build_dashboard_data(entries, registry, user, language="sv", states=None):
    """Build a minimal per-entry entity map from HA registry identities."""
    if language not in {"sv", "en"}:
        language = "en"
    labels = ({"source_quality": "Källkvalitet", "checked_at": "Senaste källkontroll",
               "equalizer_limit_a": "Rapporterad strömgräns", "plan_status": "Planstatus",
               "price_coverage": "Pristäckning", "checked": "Senaste planberäkning",
               "charger_status": "Laddboxstatus", "charger_power": "Faktisk laddeffekt",
               "control_state": "Automatisk laddstyrning",
               "connection_diagnosis": "Anslutningsdiagnostik",
               "session_energy": "Sessionsenergi", "connected": "Anslutning",
               "network_import": "Nätimport", "actual_ev_power": "Faktisk total laddeffekt"}
              if language == "sv" else
              {"source_quality": "Source quality", "checked_at": "Latest source check",
               "equalizer_limit_a": "Reported current limit", "plan_status": "Plan status",
               "price_coverage": "Price coverage", "checked": "Latest plan calculation",
               "charger_status": "Charger status", "charger_power": "Actual charging power",
               "control_state": "Automatic charging control",
               "connection_diagnosis": "Connection diagnosis",
               "session_energy": "Session energy", "connected": "Connection",
               "network_import": "Grid import", "actual_ev_power": "Actual total charging power"})
    active = [entry for entry in entries if entry.domain == DOMAIN
              and not getattr(entry, "disabled_by", None)
              and getattr(entry, "state", None) == ConfigEntryState.LOADED]
    planning_entry = next((entry for entry in active
                           if entry.data.get("provider") == "ev_advisory"), None)
    planning = None
    if planning_entry:
        planning = {}
        for key, (domain, identity) in _PLANNING_IDS.items():
            unique_id = (identity.removeprefix("ev_advisory_")
                         if identity.startswith("ev_advisory_") else identity)
            value = _lookup(registry, domain, f"{planning_entry.unique_id}_{unique_id}",
                            user, planning_entry.entry_id)
            if value is not None:
                planning[key] = value
        if not planning:
            planning = None

    chargers = []
    incomplete = []
    diagnostics = []
    for entry in active:
        if entry.data.get("provider") != "easee":
            continue
        values = {"title": entry.title, "charger_id": entry.entry_id}
        for key, (domain, identity) in _CHARGER_SUFFIXES.items():
            value = _entry_entity(registry, entry, domain, identity, user)
            if value is not None:
                values[key] = value
        # A visible, safely associated WattNav entity is required before entry
        # identifiers or labels are included in the response.
        if len(values) > 2:
            values["diagnostics"] = [
                {"entity": entity_id, "name": labels[key]}
                for key, entity_id in (
                    ("charger_status", values.get("charger_status")),
                    ("connection_diagnosis", _entry_entity(
                        registry, entry, "sensor", "unique_connection_diagnosis", user)),
                    ("charger_power", values.get("charger_power")),
                    ("session_energy", values.get("session_energy")),
                    ("connected", values.get("connected")),
                    ("source_quality", _entry_entity(registry, entry, "sensor", "unique_source_quality", user)),
                    ("checked_at", _entry_entity(registry, entry, "sensor", "unique_checked_at", user)),
                    ("equalizer_limit_a", _entry_entity(registry, entry, "sensor", "unique_equalizer_limit_a", user)),
                )
                if entity_id is not None
            ]
            chargers.append(values)

    lastvakt = {}
    for entry in active:
        if entry.data.get("provider") != "equalizer":
            continue
        for key, label in (("current_l1", "L1"), ("current_l2", "L2"),
                           ("current_l3", "L3"), ("import_kw", "Import"),
                           ("export_kw", "Export"), ("source_quality", "Source quality"),
                           ("max_current_a", "Reported maximum continuous current"),
                           ("checked_at", "Latest source check")):
            entity_id = _lookup(registry, "sensor", f"{entry.unique_id}_{key}",
                                user, entry.entry_id)
            if entity_id:
                lastvakt[key] = {"entity": entity_id, "name": label}
                if key in {"current_l1", "current_l2", "current_l3", "import_kw", "export_kw"}:
                    diagnostics.append({"entity": entity_id, "name": label, "group": "load"})
        for key in ("source_quality", "checked_at", "max_current_a"):
            entity_id = _lookup(registry, "sensor", f"{entry.unique_id}_{key}",
                                user, entry.entry_id)
            if entity_id:
                label_key = "equalizer_limit_a" if key == "max_current_a" else key
                diagnostics.append({"entity": entity_id, "name": f"{entry.title} · {labels[label_key]}"})

    if planning_entry:
        for key, label_key in (("status", "plan_status"), ("network_import", "network_import"),
                               ("actual_ev_power", "actual_ev_power"), ("price_coverage", "price_coverage"),
                               ("checked", "checked")):
            entity_id = _lookup(registry, "sensor", f"{planning_entry.unique_id}_{key}",
                                user, planning_entry.entry_id)
            if entity_id:
                diagnostics.append({"entity": entity_id, "name": labels[label_key]})

    # Read only current assignment states for vehicle-profile grouping. The
    # entity IDs have already passed the same per-entity read authorization.
    state_map = {}
    if states is not None:
        for charger in chargers:
            entity_id = charger.get("assignment")
            state = states.get(entity_id) if entity_id else None
            if state is not None:
                state_map[entity_id] = {
                    "state": state.state,
                    "attributes": {
                        "wattnav_assignment_id": state.attributes.get("wattnav_assignment_id"),
                        "wattnav_assignment_status": state.attributes.get("wattnav_assignment_status"),
                    },
                }
    return {"language": language, "planning": planning, "chargers": chargers,
            "incomplete_chargers": incomplete, "lastvakt": lastvakt,
            "diagnostics": diagnostics, "states": state_map}


def async_register_dashboard_command(hass):
    """Register a normal authenticated WebSocket command returning IDs only."""
    if hass.data.setdefault(f"{DOMAIN}_dashboard_ws_registered", False):
        return

    @websocket_api.websocket_command({
        Required("type"): "wattnav/dashboard/config",
        Optional("language", default="en"): In({"en", "sv"}),
    })
    @websocket_api.async_response
    async def dashboard_config(_hass, connection, msg):
        user = getattr(connection, "user", None)
        if user is None or not callable(getattr(getattr(user, "permissions", None), "check_entity", None)):
            raise Unauthorized()
        registry = er.async_get(hass)
        data = build_dashboard_data(
            hass.config_entries.async_entries(DOMAIN), registry, user, msg.get("language", "en"),
            getattr(hass, "states", None),
        )
        if not (data["planning"] or data["chargers"] or data["lastvakt"] or data["diagnostics"]):
            raise Unauthorized()
        connection.send_result(msg["id"], render(data))

    websocket_api.async_register_command(hass, dashboard_config)
    hass.data[f"{DOMAIN}_dashboard_ws_registered"] = True
