"""Dashboard renderer tests using only synthetic Home Assistant entity IDs."""
import sys
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import render_dashboard
from test_ev_advisory import NOW, charger, guest_input, price_state, settings
from offline_ev_advisory.energy.ev_inputs import validate_goal
from offline_ev_advisory.energy.ev_runtime import display_attributes, redacted, simulate


def config(count=2):
    planning = {key: f"sensor.wattnav_{key}" for key in (
        "status", "network_import", "actual_ev_power", "coverage", "budget",
        "horizon", "plan", "energy", "cost")}
    chargers = []
    for i in range(count):
        fields = (
            ("assignment", "select"), ("assignment_status", "sensor"),
            ("charger_status", "sensor"), ("charger_power", "sensor"),
            ("connected", "binary_sensor"), ("assigned_soc", "sensor"),
            ("target", "number"), ("strategy", "select"), ("deadline", "datetime"),
            ("confirm", "button"), ("save_profile", "button"), ("remove_goal", "button"),
            ("capacity", "number"), ("efficiency", "number"), ("max_power", "number"),
            ("manual_soc", "number"), ("charger_limit", "number"),
            ("guest_mode", "select"), ("guest_amount", "number"),
        )
        chargers.append({"title": f"Test charger {i + 1}", "charger_id": f"charger-entry-{i + 1}", **{
            key: f"{domain}.test_{key}_{i + 1}" for key, domain in fields
        }})
    return {"language": "sv", "planning": planning, "chargers": chargers}


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


class DashboardRendererTests(unittest.TestCase):
    def test_native_responsive_dashboard_supports_arbitrary_charger_count(self):
        dashboard = render_dashboard.render(config(4))
        self.assertEqual(json.loads(json.dumps(dashboard)), dashboard)
        main = dashboard["views"][0]
        self.assertEqual(len(main["sections"]), 6)  # compact overview, four charger sections, summary
        self.assertEqual(dashboard["views"][0]["max_columns"], 3)
        self.assertEqual(dashboard["views"][1]["title"], "Kvartspriser och simulerad laddning")
        self.assertEqual(dashboard["views"][2]["title"], "Fordonsprofiler")
        self.assertEqual(dashboard["views"][3]["title"], "Diagnostik")
        overview = main["sections"][0]
        self.assertEqual(overview["type"], "grid")
        self.assertEqual(overview["column_span"], 3)
        self.assertTrue(all(card["type"] == "tile" for card in overview["cards"][:-1]))
        self.assertEqual(overview["cards"][-1]["type"], "entities")
        self.assertEqual(overview["cards"][-1]["entities"], ["sensor.wattnav_budget", "sensor.wattnav_horizon"])
        charger_sections = main["sections"][1:5]
        self.assertTrue(all(section["type"] == "grid" for section in charger_sections))
        self.assertTrue(all(section["cards"][0]["type"] == "vertical-stack" for section in charger_sections))
        self.assertNotIn("Tid (UTC)", str(main["sections"][0]))
        self.assertIn("Tid (UTC)", str(dashboard["views"][1]))
        self.assertIn("charger-entry-1", str(main["sections"][-1]))
        self.assertIn("Test charger 1", str(main["sections"][-1]))
        self.assertIn("g.charger_id in names", str(main["sections"][-1]))
        self.assertNotIn("names.get(g.charger_id", str(main["sections"][-1]))
        self.assertNotIn("sensor.wattnav_energy", str(main["sections"][0]))
        self.assertIn("sensor.wattnav_energy", str(main["sections"][-1]))
        self.assertNotIn("Tilldelad bil", str(main))
        header = main["sections"][1]["cards"][0]["cards"][0]["cards"][0]
        self.assertEqual(header["type"], "horizontal-stack")
        self.assertEqual([card["type"] for card in header["cards"]], ["heading", "entities"])
        serialized = json.dumps(dashboard, ensure_ascii=False)
        self.assertIn("finish_by", serialized)
        self.assertIn("guest", serialized)
        self.assertIn("Välj en bil eller gästbil", serialized)
        self.assertNotIn("custom:", serialized)
        self.assertIs(render_dashboard.render, render_dashboard.dashboard_generator.render)
        card_types = {item.get("type") for item in walk(dashboard)}
        self.assertNotIn("gauge", card_types)

    def test_renderer_rejects_bad_entity_ids_and_unknown_language(self):
        bad = config(1)
        bad["chargers"][0]["assignment"] = "sensor.invalid Entity"
        with self.assertRaises(ValueError):
            render_dashboard.render(bad)
        with self.assertRaises(ValueError):
            render_dashboard.render({**config(1), "language": "xx"})
        english = render_dashboard.render({**config(1), "language": "en"})
        self.assertIn("Time (UTC)", str(english["views"][1]))
        self.assertIn("Plan is simulated", str(english["views"][0]))
        bad = config(1)
        bad["chargers"][0]["charger_id"] = ""
        with self.assertRaises(ValueError):
            render_dashboard.render(bad)

    def test_synthetic_plan_output_resolves_by_stable_charger_id(self):
        config_id = "private-config-entry-17"
        registered_name = "HA registered charger label"
        dashboard_name = "Dashboard display label"
        charger_entry = charger(config_id)
        charger_entry.title = registered_name
        goal = validate_goal(guest_input(), charger_entry, [charger_entry], NOW, False)
        plan = simulate([charger_entry], {config_id: goal}, settings(), price_state(), NOW)
        actual = display_attributes(plan)["goal_summary"][0]

        self.assertEqual(actual["charger_id"], config_id)
        self.assertEqual(actual["charger"], registered_name)  # retained legacy attribute
        mapping = config(1)
        mapping["chargers"][0]["charger_id"] = config_id
        mapping["chargers"][0]["title"] = dashboard_name
        dashboard = render_dashboard.render(mapping)
        private_name_map = {item["charger_id"]: item["title"] for item in mapping["chargers"]}
        displayed = private_name_map.get(actual["charger_id"],
                                         actual["charger_id"] or actual["charger"])

        self.assertEqual(displayed, dashboard_name)
        self.assertNotEqual(displayed, registered_name)
        summary = str(dashboard["views"][0]["sections"][-1])
        self.assertIn(config_id, summary)
        self.assertIn(dashboard_name, summary)
        self.assertIn("g.charger_id in names", summary)
        self.assertNotIn("g.charger_id or g.charger", summary)
        self.assertNotIn(config_id, json.dumps(redacted(plan)))
        self.assertNotIn(registered_name, json.dumps(redacted(plan)))

    def test_dashboard_handles_zero_chargers_and_duplicate_display_names(self):
        dashboard = render_dashboard.dashboard_generator.render(config(0))
        self.assertEqual(len(dashboard["views"][0]["sections"]), 3)
        three = render_dashboard.dashboard_generator.render(config(3))
        self.assertEqual(len(three["views"][0]["sections"]), 5)
        self.assertEqual(three["views"][0]["max_columns"], 3)
        duplicate = config(2)
        duplicate["chargers"][1]["title"] = duplicate["chargers"][0]["title"]
        rendered = render_dashboard.dashboard_generator.render(duplicate)
        self.assertIn("Test charger 1 (2)", str(rendered))

    def test_lastvakt_is_compact_and_diagnostics_are_separate(self):
        mapping = config(1)
        mapping["lastvakt"] = {"current_l1": {"entity": "sensor.test_l1", "name": "L1"}}
        mapping["chargers"][0]["diagnostics"] = [
            {"entity": "sensor.test_quality", "name": "Source quality"}
        ]
        dashboard = render_dashboard.dashboard_generator.render(mapping)
        self.assertIn("Lastvakt · observationer", str(dashboard["views"][0]))
        self.assertNotIn("sensor.test_quality", str(dashboard["views"][0]))
        self.assertIn("sensor.test_quality", str(dashboard["views"][3]))
        diagnostics = str(dashboard["views"][3])
        self.assertIn("measured_at", diagnostics)
        self.assertIn("observed_at", diagnostics)
        self.assertIn("timestamp_source", diagnostics)

    def test_partial_charger_mapping_keeps_available_status_but_hides_missing_controls(self):
        mapping = config(0)
        mapping["chargers"] = [{"title": "Box", "charger_id": "entry-safe",
                                "charger_status": "sensor.box_status",
                                "charger_power": "sensor.box_power"}]
        dashboard = render_dashboard.dashboard_generator.render(mapping)
        main_text = str(dashboard["views"][0])
        self.assertIn("sensor.box_status", main_text)
        self.assertIn("sensor.box_power", main_text)
        for absent in ("sensor.test_assignment_status_1", "sensor.test_assigned_soc_1",
                       "number.test_target_1", "select.test_strategy_1",
                       "datetime.test_deadline_1", "button.test_remove_goal_1"):
            self.assertNotIn(absent, main_text)

    def test_deadline_and_remove_goal_are_conditionally_presented(self):
        dashboard = render_dashboard.dashboard_generator.render(config(1))
        main_text = str(dashboard["views"][0])
        self.assertIn("'state': 'finish_by'", main_text)
        self.assertIn("'state_not': 'unavailable'", main_text)
        self.assertIn("button.test_remove_goal_1", main_text)

    def test_overview_and_charger_cards_use_native_compact_types(self):
        main = render_dashboard.dashboard_generator.render(config(3))["views"][0]
        overview = main["sections"][0]
        self.assertEqual(overview["type"], "grid")
        self.assertEqual(overview["column_span"], 3)
        self.assertTrue(all(card["type"] == "tile" for card in overview["cards"][:-1]))
        self.assertEqual(overview["cards"][-1]["type"], "entities")
        self.assertEqual(len(main["sections"][1:4]), 3)
        for section in main["sections"][1:4]:
            header = section["cards"][0]["cards"][0]["cards"][0]
            self.assertEqual(header["type"], "horizontal-stack")
            self.assertEqual(header["cards"][0]["type"], "heading")
            self.assertEqual(header["cards"][1]["type"], "entities")

    def test_compact_charger_controls_use_short_labels_and_text_soc_fallback(self):
        dashboard = render_dashboard.dashboard_generator.render(config(1))
        main = dashboard["views"][0]
        objects = list(walk(main))
        entity_rows = [row for item in objects if item.get("type") == "entities"
                       for row in item.get("entities", []) if isinstance(row, dict)]
        assignment = next(row for row in entity_rows if row.get("entity") == "select.test_assignment_1")
        self.assertEqual(assignment["name"], "")
        labels = {row.get("name") for row in entity_rows}
        self.assertTrue({"SOC", "Mål", "Strategi", "Klar senast", "Bekräfta", "Ta bort"}.issubset(labels))
        self.assertFalse(any(row.get("name") == "Bil" for row in entity_rows))
        known_controls = next(item for item in objects if item.get("type") == "entities"
                              and any(isinstance(row, dict) and row.get("name") == "SOC"
                                      for row in item.get("entities", [])))
        self.assertEqual([row.get("name") for row in known_controls["entities"]],
                         ["SOC", "Mål", "Strategi"])
        self.assertTrue(any(item.get("type") == "conditional"
                            and item.get("conditions", [{}])[0].get("state") == "finish_by"
                            for item in objects))
        self.assertTrue(any(item.get("type") == "conditional"
                            and item.get("conditions", [{}])[0].get("state_not") == "unavailable"
                            for item in objects))

    def test_missing_planner_keeps_chargers_without_inventing_plan_data(self):
        mapping = config(1)
        mapping["planning"] = None
        dashboard = render_dashboard.dashboard_generator.render(mapping)
        self.assertEqual(len(dashboard["views"]), 3)
        sections = dashboard["views"][0]["sections"]
        self.assertEqual(sections[1]["cards"][0]["type"], "vertical-stack")
        self.assertIn("laddplanering saknas", str(sections[0]).casefold())
        self.assertNotIn("wattnav_status", str(dashboard))

    def test_existing_cli_still_renders_from_packaged_shared_generator(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "dashboard.json"
            subprocess.run([
                sys.executable, str(root / "tools/render_dashboard.py"),
                "--config", str(root / "examples/dashboard-entity-map.example.json"),
                "--output", str(output),
            ], check=True, capture_output=True, text=True)
            generated = json.loads(output.read_text())
        self.assertIn("views", generated)
        self.assertEqual(generated["views"][0]["title"], "WattNav")


if __name__ == "__main__":
    unittest.main()
