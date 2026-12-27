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
    "assignment", "assignment_status", "charger_status", "charger_power", "connected",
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
               "timeline": "Kvartspriser och simulerad laddning",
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
               "status_label": "Status", "connection": "Ansluten", "power": "Effekt",
               "choose_vehicle": "Välj en bil eller gästbil för att visa relevanta laddinställningar.",
               "vehicle_missing": "Den tilldelade bilen är inte längre konfigurerad i WattNav.",
               "planning_missing": "Laddplanering saknas eller har ofullständiga entiteter; planvärden visas inte.",
               "simulation_note": "Planen är simulerad; faktisk laddning visas separat.",
               "charger_cap": "laddboxens simuleringsgräns", "profile": "avancerad fordonsprofil"},
        "en": {"overview": "WattNav · simulated overview", "summary": "Charging plan summary",
               "timeline": "Quarter prices and simulated charging",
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
               "status_label": "Status", "connection": "Connected", "power": "Power",
               "choose_vehicle": "Choose a vehicle or guest car to show relevant charging settings.",
               "vehicle_missing": "The assigned vehicle is no longer configured in WattNav.",
               "planning_missing": "EV planning is missing or has incomplete entities; plan values are not shown.",
               "simulation_note": "Plan is simulated; actual charging is shown separately.",
               "charger_cap": "charger simulation cap", "profile": "advanced vehicle profile"},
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
    overview_cards = [
        {"type": "tile", "entity": planning[key], "name": name}
        for key, name in overview_names if key in planning and key not in {"budget", "horizon"}
    ] if planning else []
    planning_controls = [planning[key] for key in ("budget", "horizon") if planning and key in planning]
    if planning_controls:
        overview_cards.append(_entity_card(planning_controls))
    overview = ({"type": "grid", "column_span": 3, "cards": overview_cards}
                if overview_cards else None)
    timeline = None
    if planning and "plan" in planning:
        timeline_content = "\n".join([
        "{% set e = '" + planning["plan"] + "' %}",
        "{% set rows = state_attr(e, 'timeline') or [] %}",
        "{% if rows %}", text["cost_note"], "",
        f"| {text['time']} | {text['price']} | {text['energy']} |", "|---|---:|---:|",
        "{% for row in rows %}| {{ row.start_utc }} | {{ row.price_sek_kwh if row.price_sek_kwh is not none else '" + text["missing"] + "' }} | {% for alias, value in row.energy_kwh_by_ev.items() %}{{ alias }}: {{ value }}{% if not loop.last %}, {% endif %}{% endfor %} |",
        "{% endfor %}{% else %}" + text["empty"] + "{% endif %}",
        "{% for g in (state_attr(e, 'goal_summary') or []) %}",
        f"- {{{{ g.alias }}}} · {{{{ g.strategy }}}} · {text['planned']} {{{{ g.planned_kwh }}}} kWh · {text['shortfall']} {{{{ g.unmet_kwh }}}} kWh · {text['cost']} {{{{ g.estimated_cost_sek }}}} SEK · {text['first_last']} {{{{ g.first_slot_utc }}}} / {{{{ g.last_slot_end_utc }}}}",
        "{% endfor %}" + text["simulation_note"],
        ])
        timeline = {"type": "markdown", "title": text["timeline"],
                    "content": timeline_content}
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
        header_cards = [{"type": "heading", "heading": title, "heading_style": "title"}]
        if "assignment" in values:
            header_cards.append(_entity_card([{"entity": values["assignment"], "name": ""}]))
        status_entities = [{"entity": values[key], "name": name}
                           for key, name in (("charger_status", text["status_label"]),
                                             ("connected", text["connection"]),
                                             ("charger_power", text["power"]))
                           if key in values]
        base = {"type": "vertical-stack", "cards": [
            {"type": "horizontal-stack", "cards": header_cards},
            *([_entity_card(status_entities)] if status_entities else []),
        ]}
        known_cards = []
        if "assigned_soc" in values:
            known_cards.extend([
                {"type": "markdown", "content": (
                    "{% set e = '" + values["assigned_soc"] + "' %}"
                    + "{% set q = state_attr(e, 'data_quality') or 'unknown_timestamp' %}"
                    + text["quality"] + ": {% if q == 'fresh' %}" + text["fresh"]
                    + "{% elif q == 'estimated_timestamp' %}" + text["estimated"]
                    + "{% elif q == 'unknown_timestamp' %}" + text["unknown_time"]
                    + "{% elif q == 'stale' %}" + text["stale"]
                    + "{% elif q == 'ambiguous' %}" + text["ambiguous"]
                    + "{% elif q == 'invalid_timestamp' %}" + text["invalid"]
                    + "{% else %}" + text["unknown"] + "{% endif %}"
                )},
            ])
        control_entities = [
            {"entity": values[key], "name": text[label]}
            for key, label in (("assigned_soc", "soc"), ("target", "target"),
                               ("strategy", "strategy")) if key in values
        ]
        if control_entities:
            known_cards.append(_entity_card(control_entities))
        if "strategy" in values and "deadline" in values:
            known_cards.append({"type": "conditional", "conditions": [_state_condition(values["strategy"], state="finish_by")],
                                "card": _entity_card([{"entity": values["deadline"], "name": text["deadline"]}])})
        if "confirm" in values:
            known_cards.append(_entity_card([{"entity": values["confirm"], "name": text["confirm"]}]))
        if "remove_goal" in values:
            known_cards.append({"type": "conditional",
                                "conditions": [_state_condition(values["remove_goal"], state_not="unavailable")],
                                "card": _entity_card([{"entity": values["remove_goal"], "name": text["remove"]}])})
        known = ({"type": "conditional",
                  "conditions": [_state_condition(values["assignment_status"], state="known")],
                  "card": {"type": "vertical-stack", "cards": known_cards}}
                 if "assignment_status" in values else None)
        guest_cards = []
        guest_entities = [
            {"entity": values[key], "name": text[label]}
            for key, label in (("guest_mode", "guest_mode"), ("guest_amount", "amount"),
                               ("max_power", "max_power"), ("strategy", "strategy"))
            if key in values
        ]
        if guest_entities:
            guest_cards.append(_entity_card(guest_entities, text["guest"]))
        if "strategy" in values and "deadline" in values:
            guest_cards.append({"type": "conditional", "conditions": [_state_condition(values["strategy"], state="finish_by")],
                                "card": _entity_card([{"entity": values["deadline"], "name": text["deadline"]}])})
        if "confirm" in values:
            guest_cards.append(_entity_card([{"entity": values["confirm"], "name": text["confirm"]}]))
        if "remove_goal" in values:
            guest_cards.append({"type": "conditional",
                                "conditions": [_state_condition(values["remove_goal"], state_not="unavailable")],
                                "card": _entity_card([{"entity": values["remove_goal"], "name": text["remove"]}])})
        guest = ({
            "type": "conditional",
            "conditions": [_state_condition(values["assignment_status"], state="guest")],
            "card": {"type": "vertical-stack", "cards": guest_cards},
        } if "assignment_status" in values else None)
        assignment_card = [card for card in (known, guest) if card is not None]
        unassigned = ({"type": "conditional",
                      "conditions": [_state_condition(values["assignment_status"], state="unassigned")],
                      "card": {"type": "markdown", "content": text["choose_vehicle"]}}
                      if "assignment_status" in values else None)
        missing_vehicle = ({"type": "conditional",
                           "conditions": [_state_condition(values["assignment_status"], state="missing_vehicle")],
                           "card": {"type": "markdown", "content": text["vehicle_missing"]}}
                           if "assignment_status" in values else None)
        assignment_card.extend(card for card in (unassigned, missing_vehicle) if card is not None)
        sections.append({"type": "grid", "cards": [
            {"type": "vertical-stack", "cards": [base, *assignment_card]}
        ]})
        advanced_cards = []
        if "charger_limit" in values:
            advanced_cards.append(_entity_card([values["charger_limit"]], f"{title} · {text['charger_cap']}"))
        profile_keys = [values[key] for key in ("capacity", "max_power", "efficiency", "manual_soc", "save_profile") if key in values]
        if profile_keys and "assignment_status" in values:
            advanced_cards.append({
                "type": "conditional",
                "conditions": [_state_condition(values["assignment_status"], state="known")],
                "card": _entity_card(profile_keys, f"{title} · {text['profile']}"),
            })
        if advanced_cards:
            advanced_sections.append({"type": "grid", "cards": [{
            "type": "vertical-stack", "cards": [
                *advanced_cards,
            ],
            }]})

    names = json.dumps(charger_names, ensure_ascii=False)
    missing, unknown = (json.dumps(text[key], ensure_ascii=False) for key in ("missing", "unknown"))
    summary_content = ""
    if planning and "plan" in planning:
        summary_content = "\n".join([
        "{% set e = '" + planning["plan"] + "' %}",
        "{% set names = " + names + " %}",
        "{% set goals = state_attr(e, 'goal_summary') or [] %}",
        text["cost_note"],
        "{% if goals %}",
        "{% for g in goals if g.charger_id in names %}",
        f"- {text['charger']} {{{{ names[g.charger_id] }}}} · {{{{ g.alias }}}} · {{{{ g.strategy or {unknown} }}}} · {text['planned']} {{{{ g.planned_kwh if g.planned_kwh is not none else {missing} }}}} kWh · {text['shortfall']} {{{{ g.unmet_kwh if g.unmet_kwh is not none else {missing} }}}} kWh · {text['cost']} {{{{ g.estimated_cost_sek if g.estimated_cost_sek is not none else {missing} }}}} SEK · {text['first_last']} {{{{ g.first_slot_utc or {unknown} }}}} / {{{{ g.last_slot_end_utc or {unknown} }}}}",
        "{% endfor %}",
        "{% else %}" + text["no_goals"] + "{% endif %}",
        text["simulation_note"],
        ])
    if planning:
        summary_cards = []
        summary_entities = [planning[key] for key in ("energy", "cost") if key in planning]
        if summary_entities:
            summary_cards.append(_entity_card(summary_entities, text["summary"]))
        if "plan" in planning:
            summary_cards.append({"type": "markdown", "content": summary_content})
        if summary_cards:
            sections.append({"type": "grid", "cards": [
                {"type": "vertical-stack", "cards": summary_cards}
            ]})

    lastvakt = config.get("lastvakt", {})
    if isinstance(lastvakt, dict):
        observed = [value for value in lastvakt.values()
                    if isinstance(value, dict) and isinstance(value.get("entity"), str)]
        if observed:
            sections.append({"type": "grid", "cards": [
                _entity_card([{"entity": item["entity"], "name": item["name"]}
                              for item in observed], text["lastvakt"])
            ]})

    diagnostics_sections = []
    global_diagnostics = config.get("diagnostics", [])
    if global_diagnostics:
        planner_status = planning.get("plan") if planning else None
        planner_cards = [_entity_card(global_diagnostics, text["diagnostics"])]
        if planner_status:
            planner_status = _entity(planner_status, "planning diagnostic")
            planner_cards.append({"type": "markdown", "content": "\n".join([
                "{% set e = '" + planner_status + "' %}",
                text["observed"] + " · latest price: {{ state_attr(e, 'latest_price_observed_at_utc') or '" + text["missing"] + "' }}",
                text["observed"] + " · oldest price: {{ state_attr(e, 'oldest_price_observed_at_utc') or '" + text["missing"] + "' }}",
                text["price_basis"] + ": {{ state_attr(e, 'price_basis') or '" + text["unknown"] + "' }}",
            ])})
        diagnostics_sections.append({"type": "grid", "cards": planner_cards})
    for raw in chargers:
        diagnostic_entities = raw.get("diagnostics", [])
        diagnostic_cards = []
        if diagnostic_entities:
            diagnostic_cards.append(_entity_card(diagnostic_entities, raw["title"]))
        soc = raw.get("assigned_soc")
        if soc:
            diagnostic_cards.append({"type": "markdown", "title": text["diagnostics"], "content": "\n".join([
                "{% set e = '" + soc + "' %}",
                text["quality"] + ": {{ state_attr(e, 'data_quality') or '" + text["unknown"] + "' }}",
                text["measured"] + ": {{ state_attr(e, 'measured_at') or '" + text["missing"] + "' }}",
                text["observed"] + ": {{ state_attr(e, 'observed_at') or '" + text["missing"] + "' }}",
                text["timestamp_source"] + ": {{ state_attr(e, 'timestamp_source') or '" + text["unknown"] + "' }}",
            ])})
        observation_lines = []
        for key in ("charger_status", "charger_power", "connected"):
            if key in raw:
                entity_id = _entity(raw[key], f"diagnostic.{key}")
                observation_lines.append(
                    "{% set e = '" + entity_id + "' %}"
                    "{{ e }} · " + text["observed"] + ": {{ state_attr(e, 'ha_observed_at') or '" + text["missing"] + "' }}"
                    " · " + text["timestamp_source"] + ": {{ state_attr(e, 'timestamp_source') or '" + text["unknown"] + "' }}"
                )
        if observation_lines:
            diagnostic_cards.append({"type": "markdown", "content": "\n".join(observation_lines)})
        if diagnostic_cards:
            diagnostics_sections.append({"type": "grid", "cards": [
                *diagnostic_cards
            ]})

    lastvakt_diagnostics = []
    for value in (config.get("lastvakt", {}) or {}).values():
        if isinstance(value, dict) and isinstance(value.get("entity"), str):
            entity_id = _entity(value["entity"], "lastvakt diagnostic")
            lastvakt_diagnostics.append(
                "{% set e = '" + entity_id + "' %}"
                "{{ e }} · " + text["observed"] + ": {{ state_attr(e, 'ha_observed_at') or '" + text["missing"] + "' }}"
                " · " + text["timestamp_source"] + ": {{ state_attr(e, 'timestamp_source') or '" + text["unknown"] + "' }}"
            )
    if lastvakt_diagnostics:
        diagnostics_sections.append({"type": "grid", "cards": [{
            "type": "markdown", "title": text["lastvakt"],
            "content": "\n".join(lastvakt_diagnostics),
        }]})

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
                         "type": "sections", "max_columns": 1,
                         "sections": [{"type": "grid", "cards": [timeline]}]})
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
