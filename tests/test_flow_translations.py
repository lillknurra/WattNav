"""Check actual field and step coverage in both distributed locales."""
import json
from pathlib import Path
import unittest
import sys
import types

ROOT = Path(__file__).resolve().parents[1] / "custom_components/wattnav"
package = types.ModuleType("wattnav_translation_tests")
package.__path__ = [str(ROOT / "providers")]
sys.modules[package.__name__] = package


class FlowTranslationsTests(unittest.TestCase):
    def test_ha_source_steps_and_options_have_labels(self):
        from wattnav_translation_tests.equalizer.model import SOURCE_KEYS as equalizer_keys
        from wattnav_translation_tests.easee.model import SOURCE_KEYS as easee_keys
        from wattnav_translation_tests.stellantis.model import SOURCE_DOMAINS as stellantis_keys
        providers = {"easee": easee_keys, "equalizer": equalizer_keys, "stellantis": stellantis_keys}
        for lang in ("en", "sv"):
            data = json.loads((ROOT / "translations" / f"{lang}.json").read_text())
            user_step = data["config"]["step"]["user"]
            self.assertEqual(set(user_step["data"]), {
                "vehicles", "chargers", "solar", "battery", "household_load"})
            self.assertIn("EV planning", user_step["description"])
            for provider, keys in providers.items():
                with self.subTest(lang=lang, provider=provider):
                    step = data["config"]["step"][provider]
                    self.assertEqual(set(step["data"]), set(keys) | {"nickname"})
                    edit = data["options"]["step"][f"{provider}_sources"]
                    self.assertEqual(set(edit["data"]), set(keys))
                    for section in (step, edit):
                        self.assertTrue(section["title"])
                        self.assertTrue(section["description"])
                        for key, label in section["data"].items():
                            self.assertTrue(label)
                            self.assertNotEqual(key, label)
                    self.assertIn(f"invalid_{provider}_sources", data["config"]["error"])
                    self.assertIn(f"invalid_{provider}_sources", data["options"]["error"])
            for provider, keys in {
                "solar": {"pv_power", "pv_measured_at"},
                "battery": {"soc", "battery_power", "battery_measured_at"},
                "household_load": {"house_load", "house_load_measured_at"},
            }.items():
                for step in (data["config"]["step"][provider],
                             data["options"]["step"][f"{provider}_sources"]):
                    self.assertTrue(step["title"])
                    self.assertTrue(step["description"])
                    expected = keys | ({"nickname"} if step is data["config"]["step"][provider] else set())
                    self.assertEqual(set(step["data"]), expected)
                    self.assertTrue(all(step["data"].values()))
                self.assertIn(f"invalid_{provider}_sources", data["config"]["error"])
                self.assertIn(f"invalid_{provider}_sources", data["options"]["error"])
            self.assertEqual(set(data["options"]["step"]["init"]["menu_options"]),
                             {"assignment", "easee_sources", "easee_control_actions"})
            self.assertTrue(data["options"]["step"]["assignment"]["data"]["assignment"])


    def test_planner_setup_options_and_entity_labels(self):
        for lang in ("en", "sv"):
            data = json.loads((ROOT / "translations" / f"{lang}.json").read_text())
            settings = {"price_source", "price_area", "price_format", "site_kw"}
            steps = data["options"]["step"]
            self.assertEqual(set(steps["planner_settings"]["data"]), settings)
            for form in (steps["planner_settings"],):
                self.assertEqual(set(form["data_description"]), settings)
                for key in settings:
                    self.assertTrue(form["data_description"][key])
                    self.assertNotEqual(form["data"][key], key)
            self.assertEqual(set(steps["planner_menu"]["menu_options"]),
                             {"planner_settings", "planner_control"})
            self.assertTrue(data["options"]["step"]["assignment"]["description"])
            self.assertTrue(data["options"]["error"]["invalid_assignment"])
            common = {"max_kw","departure","required","confirm"}
            self.assertEqual(set(steps["planner_known"]["data"]), common |
                             {"capacity_kwh","efficiency_pct","target_pct","manual_soc"})
            self.assertEqual(set(steps["planner_guest"]["data"]), common | {"guest_mode","guest_amount"})
            self.assertTrue(all(f"ev_plan_{k}" in data["entity"]["sensor"]
                                for k in ("status","energy","cost","checked","price_coverage")))
            self.assertTrue(all(f"ev_plan_{k}" in data["entity"]["sensor"]
                                for k in ("network_import", "actual_ev_power")))
            self.assertTrue(all(k in data["entity"]["button"] for k in (
                "ev_confirm_goal", "ev_save_profile", "ev_remove_goal")))
            self.assertIn("easee_assigned_vehicle_soc", data["entity"]["sensor"])
            self.assertTrue(all(k in data["entity"]["number"] for k in (
                "ev_site_budget_control", "ev_target_control", "ev_guest_amount_control",
                "ev_charger_power_cap")))
            self.assertEqual(set(data["entity"]["select"]["ev_strategy_control"]["state"]),
                             {"economic", "finish_by", "asap"})

            self.assertEqual(set(data["selector"]["planner_price_format"]["options"]),
                             {"nordpool","explicit","raw_spot"})
            self.assertEqual(set(data["selector"]["planner_guest_mode"]["options"]), {"energy","duration"})
