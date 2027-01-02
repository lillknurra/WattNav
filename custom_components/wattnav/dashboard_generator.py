"""Shared, dependency-free native Home Assistant dashboard configuration generator.

This module intentionally has no Home Assistant imports so both the integration
and the compatibility CLI use the exact same layout implementation.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ENTITY_ID = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
CHARGER_REQUIRED = {"title", "charger_id"}
CHARGER_OPTIONAL = {
    "assignment", "assignment_status", "charger_status", "control_state", "charger_power", "session_energy", "connected",
    "assigned_soc", "target", "strategy", "deadline", "confirm", "save_profile",
    "remove_goal", "capacity", "efficiency", "max_power", "manual_soc", "charger_limit",
    "guest_mode", "guest_amount",
}
PLANNING_OPTIONAL = {"status", "network_import", "actual_ev_power", "coverage", "budget", "horizon", "plan", "energy", "cost"}


def _entity(value, where):
    if not isinstance(value, str) or not ENTITY_ID.fullmatch(value):
        raise ValueError(f"Invalid entity id for {where}")
    return value


def _entity_card(entities, title=None):
    card = {"type": "entities", "entities": entities}
    if title:
        card["title"] = title
    return card


def _state_condition(entity, *, state=None, state_not=None):
    condition = {"condition": "state", "entity": entity}
    if state is not None:
        condition["state"] = state
    if state_not is not None:
        condition["state_not"] = state_not
    return condition


def render(config):
    """Return a native sections dashboard for any configured charger count."""
    language = config.get("language", "sv")
    if language not in {"sv", "en"}:
        raise ValueError("Dashboard language must be sv or en")
    text = {
        "sv": {"overview": "WattNav · simulerad översikt", "summary": "Sammanfattning av laddplan",
               "timeline": "Simulerad laddplan och kvartpriser",
               "cost_note": "Spot-/marginalpris visas enligt `price_basis`; kostnad är uppskattad och inte en komplett elräkning.",
               "empty": "Ingen simulerad plan/prisrad tillgänglig. Okända priser visas inte som noll.",
               "known": "Känt fordon · tilldelning är manuell", "guest": "Gästbil · ingen batterinivå eller kapacitet antas",
               "advanced": "Fordonsprofiler", "diagnostics": "Diagnostik", "main": "WattNav", "time": "Tid (UTC)",
               "lastvakt": "Lastvakt · observationer",
               "price": "Pris SEK/kWh", "energy": "Simulerad energi per EV (kWh)",
               "planned": "planerat", "shortfall": "underskott", "cost": "kostnad",
               "first_last": "första/sista", "charger": "laddbox", "no_goals": "Inga planmål tillgängliga.",
               "missing": "saknas", "quality": "Datakvalitet", "measured": "Mättid",
               "observed": "HA-observation", "timestamp_source": "Tidsstämpelkälla",
               "latest_check": "Senaste källkontroll", "price_basis": "Prisunderlag",
               "unknown": "okänd", "target": "Mål", "soc": "SOC",
               "strategy": "Strategi", "deadline": "Klar senast",
               "confirm": "Bekräfta", "remove": "Ta bort",
               "guest_mode": "Gästläge", "amount": "Mängd", "max_power": "Maxeffekt",
               "fresh": "Aktuell", "estimated": "Uppskattad mättid", "unknown_time": "Okänd mättid",
               "stale": "Inaktuell", "ambiguous": "Tvetydig", "invalid": "Ogiltig mättid",
               "grid_import": "Nätimport", "ev_power": "Billaddning", "budget": "Effektbudget",
               "coverage": "Pristäckning", "horizon_label": "Horisont", "vehicle": "Bil",
               "status_label": "Status", "connection": "Ansluten", "power": "Effekt", "session": "Sessionsenergi",
               "choose_vehicle": "Välj en bil eller gästbil för att visa relevanta laddinställningar.",
               "vehicle_missing": "Den tilldelade bilen är inte längre konfigurerad i WattNav.",
               "planning_missing": "Laddplanering saknas eller har ofullständiga entiteter; planvärden visas inte.",
               "simulation_note": "Planen är simulerad; faktisk laddning visas separat.",
               "charger_cap": "laddboxens simuleringsgräns", "profile": "avancerad fordonsprofil",
               "load": "Lastvakt", "timeline": "Simulerad laddplan och kvartpriser"},
        "en": {"overview": "WattNav · simulated overview", "summary": "Charging plan summary",
               "timeline": "Simulated charging plan and quarter prices",
               "cost_note": "Spot/marginal price follows `price_basis`; estimated cost is not a complete electricity bill.",
               "empty": "No simulated plan/price rows available. Unknown prices are not shown as zero.",
               "known": "Known vehicle · assignment is manual", "guest": "Guest vehicle · no battery level or capacity assumed",
               "advanced": "Vehicle profiles", "diagnostics": "Diagnostics", "main": "WattNav", "time": "Time (UTC)",
               "lastvakt": "Load monitor · observations",
               "price": "Price SEK/kWh", "energy": "Simulated energy per EV (kWh)",
               "planned": "planned", "shortfall": "shortfall", "cost": "cost",
               "first_last": "first/last", "charger": "charger", "no_goals": "No plan goals available.",
               "missing": "missing", "quality": "Data quality", "measured": "Measured at",
               "observed": "HA observation", "timestamp_source": "Timestamp source",
               "latest_check": "Latest source check", "price_basis": "Price basis",
               "unknown": "unknown", "target": "Target", "soc": "SOC",
               "strategy": "Strategy", "deadline": "Ready by",
               "confirm": "Confirm", "remove": "Remove",
               "guest_mode": "Guest mode", "amount": "Amount", "max_power": "Max power",
               "fresh": "Current", "estimated": "Estimated time", "unknown_time": "Unknown time",
               "stale": "Stale", "ambiguous": "Ambiguous", "invalid": "Invalid time",
               "grid_import": "Grid import", "ev_power": "EV charging", "budget": "Power budget",
               "coverage": "Price coverage", "horizon_label": "Horizon", "vehicle": "Vehicle",
               "status_label": "Status", "connection": "Connected", "power": "Power", "session": "Session energy",
               "choose_vehicle": "Choose a vehicle or guest car to show relevant charging settings.",
               "vehicle_missing": "The assigned vehicle is no longer configured in WattNav.",
               "planning_missing": "EV planning is missing or has incomplete entities; plan values are not shown.",
               "simulation_note": "Plan is simulated; actual charging is shown separately.",
               "charger_cap": "charger simulation cap", "profile": "advanced vehicle profile",
               "load": "Load monitor", "timeline": "Simulated charging plan and quarter prices"},
    }[language]
    raw_planning = config.get("planning")
    planning = None
    if raw_planning is not None:
        if not isinstance(raw_planning, dict) or set(raw_planning) - PLANNING_OPTIONAL:
            raise ValueError("Invalid planning entity mapping")
        planning = {key: _entity(value, f"planning.{key}")
                    for key, value in raw_planning.items()}
        if not planning:
            planning = None
    chargers = config.get("chargers")
    if not isinstance(chargers, list):
        raise ValueError("Charger mappings must be a list")

    overview_names = (("status", text["status_label"]),
                      ("network_import", text["grid_import"]),
                      ("actual_ev_power", text["ev_power"]),
                      ("coverage", text["coverage"]),
                      ("budget", text["budget"]), ("horizon", text["horizon_label"]))
    raw_lastvakt = config.get("lastvakt", {})
    lastvakt_entities = ({key: _entity(item["entity"], f"lastvakt.{key}") for key, item in raw_lastvakt.items()
                          if isinstance(item, dict) and isinstance(item.get("entity"), str)}
                         if isinstance(raw_lastvakt, dict) else {})
    overview_cards = ([{"type": "custom:wattnav-overview-card", "planning": planning,
                        "lastvakt": lastvakt_entities}]
                      if planning else [])
    overview = ({"type": "grid", "column_span": 3, "cards": overview_cards}
                if overview_cards else None)
    timeline = None
    if planning and "plan" in planning:
        timeline = {"type": "custom:wattnav-planner-card", "plan": planning["plan"],
                    "budget": planning.get("budget"), "horizon": planning.get("horizon"),
                    # A section spanning three view columns can have 36 grid
                    # columns. The card default of 12 covers only one third;
                    # "full" spans the section at any viewport width.
                    "grid_options": {"columns": "full", "rows": "auto"},
                    "assignments": [{"charger_id": charger["charger_id"],
                                     "entity": charger.get("assignment")}
                                    for charger in chargers if charger.get("assignment")]}
    # Keep the dashboard's landing view charger-first. The long quarter table
    # lives in a separate view so it cannot push the physical charger cards down.
    sections = ([overview]
                if overview else [])
    if not planning:
        sections.append({"type": "grid", "cards": [{"type": "markdown", "content":
            text["planning_missing"]}]})
    if not chargers:
        sections.append({"type": "grid", "cards": [{"type": "markdown", "content":
            "No configured WattNav chargers are available." if language == "en"
            else "Inga konfigurerade WattNav-laddboxar är tillgängliga."}]})
    if config.get("incomplete_chargers"):
        titles = ", ".join(str(name) for name in config["incomplete_chargers"])
        sections.append({"type": "grid", "cards": [{"type": "markdown", "content":
            ("Incomplete charger entities were omitted: " if language == "en" else
             "Ofullständiga laddboxentiteter utelämnades: ") + titles}]})
    advanced_sections = []
    profile_by_vehicle = {}
    seen_titles = {}
    charger_names = {}
    charger_ids = set()
    for index, raw in enumerate(chargers, 1):
        if not isinstance(raw, dict) or CHARGER_REQUIRED - raw.keys() or set(raw) - (CHARGER_REQUIRED | CHARGER_OPTIONAL | {"diagnostics"}):
            raise ValueError(f"Charger {index} has an invalid mapping")
        title = raw["title"]
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"Invalid charger title at index {index}")
        charger_id = raw.get("charger_id")
        if not isinstance(charger_id, str) or not charger_id.strip() or charger_id in charger_ids:
            raise ValueError(f"Invalid or duplicate charger_id at index {index}")
        seen_titles[title] = seen_titles.get(title, 0) + 1
        if seen_titles[title] > 1:
            title = f"{title} ({seen_titles[title]})"
        charger_ids.add(charger_id)
        charger_names[charger_id] = title
        values = {key: _entity(raw[key], f"charger[{index}].{key}")
                  for key in CHARGER_OPTIONAL if key in raw}
        card_config = {"type": "custom:wattnav-charger-card", "title": title,
                       "charger_id": charger_id, **values,
                       "plan": planning.get("plan") if planning else None}
        sections.append({"type": "grid", "cards": [card_config]})
        assignment_entity = values.get("assignment")
        assignment_state = config.get("states", {}).get(assignment_entity, {}) if assignment_entity else {}
        assignment_attributes = assignment_state.get("attributes", {})
        assignment_status = assignment_attributes.get("wattnav_assignment_status")
        assigned_vehicle = assignment_attributes.get("wattnav_assignment_id")
        assigned_name = assignment_state.get("state")
        # A profile is a vehicle, not a charger. Missing or non-known current
        # assignment state must not create a speculative vehicle profile.
        if assignment_status != "known" or not assigned_name:
            continue
        profile_key = assigned_vehicle or (f"name:{assigned_name}" if assigned_name else charger_id)
        profile = profile_by_vehicle.get(profile_key)
        if profile is None:
            profile_values = {key: value for key, value in values.items()
                              if key in {"assignment", "assignment_status", "capacity",
                                         "max_power", "efficiency", "manual_soc", "save_profile"}}
            profile = {"type": "custom:wattnav-profile-card", "title": assigned_name or title,
                       "charger_id": charger_id, **profile_values}
            profile_by_vehicle[profile_key] = profile
            advanced_sections.append({"type": "grid", "cards": [profile]})
        else:
            # Keep the first known assignment as the vehicle profile source;
            # never expose a charger or vehicle reassignment control here.
            for key in ("capacity", "max_power", "efficiency", "manual_soc", "save_profile"):
                if key not in profile and key in values:
                    profile[key] = values[key]

    # Guest/unknown is a useful profile context even when no charger is
    # currently assigned to a guest vehicle. It is intentionally read-only.
    advanced_sections.append({"type": "grid", "cards": [{
        "type": "custom:wattnav-profile-card",
        "title": "Gästbil / okänd" if language == "sv" else "Guest / unknown",
        "profile_kind": "guest",
    }]})

    lastvakt = config.get("lastvakt", {})
    if isinstance(lastvakt, dict):
        observed = [value for value in lastvakt.values()
                    if isinstance(value, dict) and isinstance(value.get("entity"), str)]
        if observed:
            load_card = {
                "type": "custom:wattnav-lastvakt-card",
                **{key: _entity(item["entity"], f"lastvakt.{key}") for key, item in lastvakt.items()
                   if isinstance(item, dict) and isinstance(item.get("entity"), str)},
            }
            if not overview:
                sections.append({"type": "grid", "column_span": 3, "cards": [load_card]})

    diagnostic_items = []
    diagnostic_positions = {}

    def add_diagnostic(item):
        entity = item["entity"]
        position = diagnostic_positions.get(entity)
        if position is None:
            diagnostic_positions[entity] = len(diagnostic_items)
            diagnostic_items.append(item)
        elif item.get("group") == "load":
            diagnostic_items[position] = item
    for item in config.get("diagnostics", []):
        if isinstance(item, dict) and isinstance(item.get("entity"), str):
            add_diagnostic({"entity": _entity(item["entity"], "diagnostic"),
                            "name": str(item.get("name", text["diagnostics"])),
                            "group": str(item.get("group", "planning"))})
    if planning and "plan" in planning:
        add_diagnostic({"entity": planning["plan"], "name": text["timeline"],
                        "plan": True, "group": "planning"})
    for raw in chargers:
        for item in raw.get("diagnostics", []):
            if isinstance(item, dict) and isinstance(item.get("entity"), str):
                add_diagnostic({"entity": _entity(item["entity"], "charger diagnostic"),
                                "name": f"{raw['title']} · {item.get('name', text['diagnostics'])}",
                                "group": str(item.get("group", "boxes"))})
        for key, name in (("assigned_soc", "SOC"), ("charger_status", text["status_label"]),
                          ("charger_power", text["power"]), ("session_energy", text["session"]),
                          ("connected", text["connection"])):
            if key in raw:
                add_diagnostic({"entity": _entity(raw[key], f"diagnostic.{key}"),
                                "name": f"{raw['title']} · {name}",
                                "group": "vehicles" if key == "assigned_soc" else "boxes"})
    for key, item in (config.get("lastvakt", {}) or {}).items():
        if isinstance(item, dict) and isinstance(item.get("entity"), str):
            add_diagnostic({"entity": _entity(item["entity"], "lastvakt diagnostic"),
                            "name": f"{text['load']} · {item.get('name', key)}",
                            "group": "load"})
    diagnostics_sections = ([{"type": "grid", "column_span": 3, "cards": [{
        "type": "custom:wattnav-diagnostics-card", "items": diagnostic_items,
        "grid_options": {"columns": "full", "rows": "auto"},
    }]}] if diagnostic_items else [])

    views = [
        {"title": text["main"], "path": "wattnav-ev", "type": "sections",
         "max_columns": 3, "sections": sections},
        {"title": text["advanced"], "path": "wattnav-ev-profiles", "type": "sections",
         "max_columns": 3, "sections": advanced_sections},
        {"title": text["diagnostics"], "path": "wattnav-ev-diagnostics", "type": "sections",
         "max_columns": 3, "sections": diagnostics_sections},
    ]
    if planning and "plan" in planning:
        views.insert(1, {"title": text["timeline"], "path": "wattnav-ev-quarters",
                         "type": "sections", "max_columns": 3,
                         "sections": [{"type": "grid", "column_span": 3, "cards": [timeline]}]})
    return {"views": views}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path, help="Private local entity-map JSON")
    parser.add_argument("--output", required=True, type=Path, help="Generated Lovelace YAML/JSON path")
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    result = render(config)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
