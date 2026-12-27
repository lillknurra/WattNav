"""Render a generic native Home Assistant dashboard from a local entity map.

The mapping is installation-local and must not be added to public Git.
Output is JSON, which is valid YAML and avoids a YAML library dependency.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ENTITY_ID = re.compile(r"^[a-z0-9_]+\.[a-z0-9_]+$")
CHARGER_REQUIRED = {
    "title", "assignment", "assignment_status", "charger_status", "charger_power",
    "connected", "assigned_soc", "target", "strategy", "deadline", "confirm",
    "save_profile", "remove_goal", "capacity", "efficiency", "max_power",
    "manual_soc", "charger_limit", "guest_mode", "guest_amount",
}
PLANNING_REQUIRED = {"status", "network_import", "actual_ev_power", "coverage", "budget", "horizon", "plan", "energy", "cost"}


def _entity(value, where):
    if not isinstance(value, str) or not ENTITY_ID.fullmatch(value):
        raise ValueError(f"Invalid entity id for {where}")
    return value


def _entities(mapping, keys, where):
    if not isinstance(mapping, dict) or keys - mapping.keys():
        raise ValueError(f"Missing {where} entity mapping fields")
    return {key: _entity(mapping[key], f"{where}.{key}") for key in keys}


def _entity_card(entities, title=None):
    card = {"type": "entities", "entities": entities}
    if title:
        card["title"] = title
    return card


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
               "advanced": "EV-profiler", "main": "EV-planering", "time": "Tid (UTC)",
               "price": "Pris SEK/kWh", "energy": "Simulerad energi per EV (kWh)",
               "planned": "planerat", "shortfall": "underskott", "cost": "kostnad",
               "first_last": "första/sista", "charger": "laddbox", "no_goals": "Inga planmål tillgängliga.",
               "missing": "saknas", "quality": "Datakvalitet", "measured": "Mättid",
               "observed": "HA-observation", "unknown": "okänd",
               "simulation_note": "Planen är simulerad; faktisk laddning visas separat.",
               "charger_cap": "laddboxens simuleringsgräns", "profile": "avancerad fordonsprofil"},
        "en": {"overview": "WattNav · simulated overview", "summary": "Charging plan summary",
               "timeline": "Quarter prices and simulated charging",
               "cost_note": "Spot/marginal price follows `price_basis`; estimated cost is not a complete electricity bill.",
               "empty": "No simulated plan/price rows available. Unknown prices are not shown as zero.",
               "known": "Known vehicle · assignment is manual", "guest": "Guest vehicle · no battery level or capacity assumed",
               "advanced": "EV profiles", "main": "EV planning", "time": "Time (UTC)",
               "price": "Price SEK/kWh", "energy": "Simulated energy per EV (kWh)",
               "planned": "planned", "shortfall": "shortfall", "cost": "cost",
               "first_last": "first/last", "charger": "charger", "no_goals": "No plan goals available.",
               "missing": "missing", "quality": "Data quality", "measured": "Measured at",
               "observed": "HA observation", "unknown": "unknown",
               "simulation_note": "Plan is simulated; actual charging is shown separately.",
               "charger_cap": "charger simulation cap", "profile": "advanced vehicle profile"},
    }[language]
    planning = _entities(config.get("planning"), PLANNING_REQUIRED, "planning")
    chargers = config.get("chargers")
    if not isinstance(chargers, list) or not chargers:
        raise ValueError("At least one charger mapping is required")

    overview = _entity_card([
        planning["status"], planning["network_import"], planning["actual_ev_power"],
        planning["coverage"], planning["budget"], planning["horizon"],
    ], text["overview"])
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
    timeline = {
        "type": "markdown", "title": text["timeline"],
        "content": timeline_content,
    }
    # Keep the dashboard's landing view charger-first. The long quarter table
    # lives in a separate view so it cannot push the physical charger cards down.
    sections = [{"type": "grid", "cards": [overview]}]
    advanced_sections = []
    seen_titles = set()
    charger_names = {}
    charger_ids = set()
    for index, raw in enumerate(chargers, 1):
        if not isinstance(raw, dict) or CHARGER_REQUIRED - raw.keys():
            raise ValueError(f"Charger {index} is missing required fields")
        title = raw["title"]
        if not isinstance(title, str) or not title.strip() or title in seen_titles:
            raise ValueError(f"Invalid or duplicate charger title at index {index}")
        charger_id = raw.get("charger_id")
        if not isinstance(charger_id, str) or not charger_id.strip() or charger_id in charger_ids:
            raise ValueError(f"Invalid or duplicate charger_id at index {index}")
        seen_titles.add(title)
        charger_ids.add(charger_id)
        charger_names[charger_id] = title
        values = {key: _entity(raw[key], f"charger[{index}].{key}")
                  for key in CHARGER_REQUIRED - {"title"}}
        base = {"type": "vertical-stack", "cards": [
            {"type": "horizontal-stack", "cards": [
                {"type": "heading", "heading": title, "heading_style": "title"},
                {"type": "entities", "entities": [values["assignment"]],
                 "show_header_toggle": False},
            ]},
            _entity_card([values["charger_status"], values["connected"], values["charger_power"]]),
        ]}
        known = {
            "type": "conditional",
            "conditions": [{"entity": values["assignment_status"], "state": "known"}],
            "card": {"type": "vertical-stack", "cards": [
                {"type": "gauge", "entity": values["assigned_soc"], "min": 0, "max": 100,
                 "severity": {"green": 70, "yellow": 35, "red": 0}},
                {"type": "markdown", "content": (
                    "{% set e = '" + values["assigned_soc"] + "' %}"
                    + text["quality"] + ": {{ state_attr(e, 'data_quality') or '" + text["unknown"] + "' }} · "
                    + text["measured"] + ": {{ state_attr(e, 'measured_at') or '" + text["unknown"] + "' }} · "
                    + text["observed"] + ": {{ state_attr(e, 'observed_at') or '" + text["unknown"] + "' }}"
                )},
                {"type": "entities", "title": text["known"], "entities": [
                    values["target"], values["strategy"]]},
                {"type": "conditional", "conditions": [{"entity": values["strategy"], "state": "finish_by"}],
                 "card": _entity_card([values["deadline"]])},
                _entity_card([values["confirm"], values["remove_goal"]]),
            ]},
        }
        guest = {
            "type": "conditional",
            "conditions": [{"entity": values["assignment_status"], "state": "guest"}],
            "card": {"type": "vertical-stack", "cards": [
                _entity_card([values["guest_mode"], values["guest_amount"], values["max_power"],
                              values["strategy"]], text["guest"]),
                {"type": "conditional", "conditions": [{"entity": values["strategy"], "state": "finish_by"}],
                 "card": _entity_card([values["deadline"]])},
                _entity_card([values["confirm"], values["remove_goal"]]),
            ]},
        }
        sections.append({"type": "grid", "cards": [{
            "type": "vertical-stack", "cards": [base, known, guest],
        }]})
        advanced_sections.append({"type": "grid", "cards": [{
            "type": "vertical-stack", "cards": [
                _entity_card([values["charger_limit"]], f"{title} · {text['charger_cap']}"),
                {
                    "type": "conditional",
                    "conditions": [{"entity": values["assignment_status"], "state": "known"}],
                    "card": _entity_card([
                        values["capacity"], values["max_power"], values["efficiency"],
                        values["manual_soc"], values["save_profile"],
                    ], f"{title} · {text['profile']}"),
                },
            ],
        }]})

    names = json.dumps(charger_names, ensure_ascii=False)
    missing, unknown = (json.dumps(text[key], ensure_ascii=False) for key in ("missing", "unknown"))
    summary_content = "\n".join([
        "{% set e = '" + planning["plan"] + "' %}",
        "{% set names = " + names + " %}",
        "{% set goals = state_attr(e, 'goal_summary') or [] %}",
        text["cost_note"],
        "{% if goals %}",
        "{% for g in goals %}",
        f"- {text['charger']} {{{{ names.get(g.charger_id, g.charger_id or g.charger) }}}} · {{{{ g.alias }}}} · {{{{ g.strategy or {unknown} }}}} · {text['planned']} {{{{ g.planned_kwh if g.planned_kwh is not none else {missing} }}}} kWh · {text['shortfall']} {{{{ g.unmet_kwh if g.unmet_kwh is not none else {missing} }}}} kWh · {text['cost']} {{{{ g.estimated_cost_sek if g.estimated_cost_sek is not none else {missing} }}}} SEK · {text['first_last']} {{{{ g.first_slot_utc or {unknown} }}}} / {{{{ g.last_slot_end_utc or {unknown} }}}}",
        "{% endfor %}",
        "{% else %}" + text["no_goals"] + "{% endif %}",
        text["simulation_note"],
    ])
    summary = {"type": "vertical-stack", "cards": [
        _entity_card([planning["energy"], planning["cost"]], text["summary"]),
        {"type": "markdown", "content": summary_content},
    ]}
    sections.append({"type": "grid", "cards": [summary]})

    return {"views": [
        {"title": text["main"], "path": "wattnav-ev", "type": "sections",
         "max_columns": 3, "sections": sections},
        {"title": text["timeline"], "path": "wattnav-ev-quarters", "type": "sections",
         "max_columns": 1, "sections": [{"type": "grid", "cards": [timeline]}]},
        {"title": text["advanced"], "path": "wattnav-ev-profiles", "type": "sections",
         "max_columns": 3, "sections": advanced_sections},
    ]}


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
