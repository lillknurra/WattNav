"""Dashboard renderer tests using only synthetic Home Assistant entity IDs."""
import sys
import json
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import render_dashboard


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


class DashboardRendererTests(unittest.TestCase):
    def test_native_responsive_dashboard_supports_arbitrary_charger_count(self):
        dashboard = render_dashboard.render(config(4))
        self.assertEqual(json.loads(json.dumps(dashboard)), dashboard)
        main = dashboard["views"][0]
        self.assertEqual(len(main["sections"]), 6)  # overview, four chargers, summary
        self.assertEqual(dashboard["views"][0]["max_columns"], 3)
        self.assertEqual(dashboard["views"][1]["title"], "Kvartspriser och simulerad laddning")
        self.assertEqual(dashboard["views"][2]["title"], "EV-profiler")
        self.assertEqual(main["sections"][1]["cards"][0]["type"], "vertical-stack")
        self.assertNotIn("Tid (UTC)", str(main["sections"][0]))
        self.assertIn("Tid (UTC)", str(dashboard["views"][1]))
        self.assertIn("charger-entry-1", str(main["sections"][-1]))
        self.assertIn("Test charger 1", str(main["sections"][-1]))
        self.assertIn("names.get(g.charger, g.charger)", str(main["sections"][-1]))
        self.assertNotIn("sensor.wattnav_energy", str(main["sections"][0]))
        self.assertIn("sensor.wattnav_energy", str(main["sections"][-1]))
        self.assertNotIn("Tilldelad bil", str(main))
        header = main["sections"][1]["cards"][0]["cards"][0]["cards"][0]
        self.assertEqual(header["type"], "horizontal-stack")
        self.assertEqual([card["type"] for card in header["cards"]], ["heading", "entities"])
        serialized = str(dashboard)
        self.assertIn("finish_by", serialized)
        self.assertIn("guest", serialized)
        self.assertNotIn("custom:", serialized)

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


if __name__ == "__main__":
    unittest.main()
