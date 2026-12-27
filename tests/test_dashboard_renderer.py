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
        chargers.append({"title": f"Test charger {i + 1}", **{
            key: f"{domain}.test_{key}_{i + 1}" for key, domain in fields
        }})
    return {"language": "sv", "planning": planning, "chargers": chargers}


class DashboardRendererTests(unittest.TestCase):
    def test_native_responsive_dashboard_supports_arbitrary_charger_count(self):
        dashboard = render_dashboard.render(config(4))
        self.assertEqual(json.loads(json.dumps(dashboard)), dashboard)
        self.assertEqual(len(dashboard["views"][0]["sections"]), 5)
        self.assertEqual(dashboard["views"][0]["max_columns"], 3)
        self.assertEqual(dashboard["views"][1]["title"], "EV-profiler")
        self.assertEqual(dashboard["views"][0]["sections"][1]["cards"][0]["type"], "vertical-stack")
        self.assertIn("Tid (UTC)", str(dashboard["views"][0]["sections"][0]))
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
        content = str(english["views"][0]["sections"][0])
        self.assertIn("Time (UTC)", content)
        self.assertIn("Plan is simulated", content)


if __name__ == "__main__":
    unittest.main()
