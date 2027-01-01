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
            ("charger_status", "sensor"), ("charger_power", "sensor"), ("session_energy", "sensor"),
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
    def test_packaged_dashboard_cards_support_arbitrary_charger_count(self):
        dashboard = render_dashboard.render(config(4))
        self.assertEqual(json.loads(json.dumps(dashboard)), dashboard)
        main = dashboard["views"][0]
        self.assertEqual(len(main["sections"]), 5)  # overview and four charger sections
        self.assertEqual(dashboard["views"][0]["max_columns"], 3)
        self.assertEqual(dashboard["views"][1]["title"], "Simulerad laddplan och kvartpriser")
        self.assertEqual(dashboard["views"][2]["title"], "Fordonsprofiler")
        self.assertEqual(dashboard["views"][3]["title"], "Diagnostik")
        overview = main["sections"][0]
        self.assertEqual(overview["type"], "grid")
        self.assertEqual(overview["column_span"], 3)
        self.assertEqual(overview["cards"][0]["type"], "custom:wattnav-overview-card")
        charger_sections = main["sections"][1:5]
        self.assertTrue(all(section["type"] == "grid" for section in charger_sections))
        self.assertTrue(all(section["cards"][0]["type"] == "custom:wattnav-charger-card" for section in charger_sections))
        self.assertIn("charger-entry-1", str(charger_sections[0]))
        self.assertIn("Test charger 1", str(charger_sections[0]))
        planner_card = dashboard["views"][1]["sections"][0]["cards"][0]
        self.assertEqual(dashboard["views"][1]["max_columns"], 3)
        self.assertEqual(dashboard["views"][1]["sections"][0]["column_span"], 3)
        self.assertEqual(planner_card["type"], "custom:wattnav-planner-card")
        self.assertEqual([item["charger_id"] for item in planner_card["assignments"]],
                         [item["charger_id"] for item in config(4)["chargers"]])
        self.assertEqual(dashboard["views"][2]["sections"][0]["cards"][0]["type"], "custom:wattnav-profile-card")
        self.assertNotIn("Tilldelad bil", str(main))
        self.assertTrue(all(section["cards"][0]["charger_id"] for section in charger_sections))
        serialized = json.dumps(dashboard, ensure_ascii=False)
        self.assertIn("datetime.test_deadline_1", serialized)
        self.assertIn("guest_mode", serialized)
        rendered_load = render_dashboard.render({**config(1), "lastvakt": {"import_kw": {"entity": "sensor.import", "name": "Import"}}})
        self.assertIn("sensor.import", str(rendered_load["views"][0]["sections"][0]))
        self.assertIs(render_dashboard.render, render_dashboard.dashboard_generator.render)
        card_types = {item.get("type") for item in walk(dashboard)}
        self.assertIn("custom:wattnav-overview-card", card_types)

    def test_renderer_rejects_bad_entity_ids_and_unknown_language(self):
        bad = config(1)
        bad["chargers"][0]["assignment"] = "sensor.invalid Entity"
        with self.assertRaises(ValueError):
            render_dashboard.render(bad)
        with self.assertRaises(ValueError):
            render_dashboard.render({**config(1), "language": "xx"})
        english = render_dashboard.render({**config(1), "language": "en"})
        self.assertEqual(english["views"][1]["sections"][0]["cards"][0]["type"], "custom:wattnav-planner-card")
        frontend = (Path(__file__).resolve().parents[1] / "custom_components/wattnav/www/dashboard-cards.js").read_text()
        self.assertIn("Plan values are simulated", frontend)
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
        charger_card = dashboard["views"][0]["sections"][1]["cards"][0]
        self.assertEqual(charger_card["charger_id"], config_id)
        self.assertEqual(charger_card["title"], dashboard_name)
        self.assertNotIn(config_id, json.dumps(redacted(plan)))
        self.assertNotIn(registered_name, json.dumps(redacted(plan)))

    def test_dashboard_handles_zero_chargers_and_duplicate_display_names(self):
        dashboard = render_dashboard.dashboard_generator.render(config(0))
        self.assertEqual(len(dashboard["views"][0]["sections"]), 2)
        three = render_dashboard.dashboard_generator.render(config(3))
        self.assertEqual(len(three["views"][0]["sections"]), 4)
        self.assertEqual(three["views"][0]["max_columns"], 3)
        duplicate = config(2)
        duplicate["chargers"][1]["title"] = duplicate["chargers"][0]["title"]
        rendered = render_dashboard.dashboard_generator.render(duplicate)
        self.assertIn("Test charger 1 (2)", str(rendered))

    def test_lastvakt_is_compact_and_diagnostics_are_separate(self):
        mapping = config(1)
        mapping["lastvakt"] = {"current_l1": {"entity": "sensor.test_l1", "name": "L1"}}
        mapping["chargers"][0]["diagnostics"] = [
            {"entity": "sensor.test_quality", "name": "Source quality", "group": "vehicles"}
        ]
        dashboard = render_dashboard.dashboard_generator.render(mapping)
        self.assertIn("sensor.test_l1", str(dashboard["views"][0]["sections"][0]))
        self.assertNotIn("sensor.test_quality", str(dashboard["views"][0]))
        self.assertIn("sensor.test_quality", str(dashboard["views"][3]))
        self.assertIn("sensor.test_session_energy_1", str(dashboard["views"][3]))
        diagnostic_card = dashboard["views"][3]["sections"][0]["cards"][0]
        self.assertEqual(dashboard["views"][3]["sections"][0]["column_span"], 3)
        groups = {item["group"] for item in diagnostic_card["items"]}
        self.assertIn("vehicles", groups)
        self.assertIn("load", groups)
        self.assertIn("custom:wattnav-diagnostics-card", str(dashboard["views"][3]))
        self.assertNotIn("custom:wattnav-lastvakt-card", str(dashboard["views"][0]))

    def test_vehicle_profiles_are_grouped_by_assignment_and_omit_reassignment_fields(self):
        mapping = config(4)
        mapping["states"] = {
            "select.test_assignment_1": {"state": "Car A", "attributes": {"wattnav_assignment_id": "car-a", "wattnav_assignment_status": "known"}},
            "select.test_assignment_2": {"state": "Car A", "attributes": {"wattnav_assignment_id": "car-a", "wattnav_assignment_status": "known"}},
            "select.test_assignment_3": {"state": "Car B", "attributes": {"wattnav_assignment_id": "car-b", "wattnav_assignment_status": "known"}},
            "select.test_assignment_4": {"state": "Unassigned", "attributes": {"wattnav_assignment_id": "unassigned", "wattnav_assignment_status": "unassigned"}},
        }
        profiles = render_dashboard.dashboard_generator.render(mapping)["views"][2]["sections"]
        self.assertEqual(len(profiles), 3)
        self.assertEqual(profiles[0]["cards"][0]["title"], "Car A")
        self.assertIn("assignment", profiles[0]["cards"][0])  # read-only profile scoping; no UI selector
        self.assertNotIn("target", profiles[0]["cards"][0])
        self.assertNotIn("charger_limit", profiles[0]["cards"][0])
        self.assertEqual(profiles[1]["cards"][0]["title"], "Car B")
        guest_profile = profiles[2]["cards"][0]
        self.assertEqual(guest_profile["title"], "Gästbil / okänd")
        self.assertEqual(guest_profile["profile_kind"], "guest")
        self.assertNotIn("assignment", guest_profile)

        no_assignments = render_dashboard.dashboard_generator.render(config(2))["views"][2]["sections"]
        self.assertEqual(len(no_assignments), 1)
        self.assertEqual(no_assignments[0]["cards"][0]["profile_kind"], "guest")

    def test_diagnostics_deduplicate_with_lastvakt_group_precedence(self):
        mapping = config(1)
        mapping["diagnostics"] = [{"entity": "sensor.equalizer_quality", "name": "quality", "group": "planning"}]
        mapping["lastvakt"] = {"source_quality": {"entity": "sensor.equalizer_quality", "name": "quality"}}
        view = render_dashboard.dashboard_generator.render(mapping)["views"][3]
        items = view["sections"][0]["cards"][0]["items"]
        matches = [item for item in items if item["entity"] == "sensor.equalizer_quality"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["group"], "load")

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
        self.assertIn("datetime.test_deadline_1", main_text)
        self.assertIn("button.test_remove_goal_1", main_text)

    def test_overview_and_charger_cards_use_packaged_compact_types(self):
        main = render_dashboard.dashboard_generator.render(config(3))["views"][0]
        overview = main["sections"][0]
        self.assertEqual(overview["type"], "grid")
        self.assertEqual(overview["column_span"], 3)
        self.assertEqual(overview["cards"][0]["type"], "custom:wattnav-overview-card")
        self.assertEqual(len(main["sections"][1:4]), 3)
        for section in main["sections"][1:4]:
            self.assertEqual(section["cards"][0]["type"], "custom:wattnav-charger-card")

    def test_planner_and_diagnostics_cards_explicitly_fill_their_sections(self):
        dashboard = render_dashboard.dashboard_generator.render(config(3))
        planner_view = next(view for view in dashboard["views"]
                            if view["path"] == "wattnav-ev-quarters")
        diagnostics_view = next(view for view in dashboard["views"]
                                if view["path"] == "wattnav-ev-diagnostics")
        planner = planner_view["sections"][0]["cards"][0]
        diagnostics = diagnostics_view["sections"][0]["cards"][0]
        self.assertEqual(planner["type"], "custom:wattnav-planner-card")
        self.assertEqual(diagnostics["type"], "custom:wattnav-diagnostics-card")
        self.assertEqual(planner["grid_options"], {"columns": "full", "rows": "auto"})
        self.assertEqual(diagnostics["grid_options"], {"columns": "full", "rows": "auto"})

    def test_compact_charger_controls_use_short_labels_and_text_soc_fallback(self):
        dashboard = render_dashboard.dashboard_generator.render(config(1))
        main = dashboard["views"][0]
        card = main["sections"][1]["cards"][0]
        self.assertEqual(card["assignment"], "select.test_assignment_1")
        self.assertEqual(card["assigned_soc"], "sensor.test_assigned_soc_1")
        self.assertEqual(card["target"], "number.test_target_1")
        self.assertEqual(card["strategy"], "select.test_strategy_1")
        self.assertEqual(card["deadline"], "datetime.test_deadline_1")
        self.assertEqual(card["confirm"], "button.test_confirm_1")
        self.assertEqual(card["remove_goal"], "button.test_remove_goal_1")
        frontend = (Path(__file__).resolve().parents[1] / "custom_components/wattnav/www/dashboard-cards.js").read_text()
        self.assertIn("this.t(\"manualAssignment\")", frontend)
        self.assertIn("aria-label=\"${this.t(\"battery\")}", frontend)

    def test_missing_planner_keeps_chargers_without_inventing_plan_data(self):
        mapping = config(1)
        mapping["planning"] = None
        dashboard = render_dashboard.dashboard_generator.render(mapping)
        self.assertEqual(len(dashboard["views"]), 3)
        sections = dashboard["views"][0]["sections"]
        self.assertEqual(sections[1]["cards"][0]["type"], "custom:wattnav-charger-card")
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
