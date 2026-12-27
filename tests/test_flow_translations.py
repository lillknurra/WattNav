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
            self.assertEqual(set(data["options"]["step"]["init"]["menu_options"]),
                             {"assignment", "easee_sources"})
            self.assertTrue(data["options"]["step"]["assignment"]["data"]["assignment"])


    def test_planner_setup_options_and_entity_labels(self):
        for lang in ("en", "sv"):
            data = json.loads((ROOT / "translations" / f"{lang}.json").read_text())
            settings = {"price_source", "price_area", "price_format", "site_kw", "horizon_hours"}
            self.assertEqual(set(data["config"]["step"]["ev_advisory"]["data"]), settings)
            steps = data["options"]["step"]
            self.assertEqual(set(steps["planner_settings"]["data"]), settings)
            for form in (data["config"]["step"]["ev_advisory"], steps["planner_settings"]):
                self.assertEqual(set(form["data_description"]), settings)
                for key in settings:
                    self.assertTrue(form["data_description"][key])
                    self.assertNotEqual(form["data"][key], key)
            self.assertEqual(set(steps["planner_menu"]["menu_options"]),
                             {"planner_settings", "planner_select", "planner_remove"})
            common = {"max_kw","departure","required","confirm"}
            self.assertEqual(set(steps["planner_known"]["data"]), common |
                             {"capacity_kwh","efficiency_pct","target_pct","manual_soc"})
            self.assertEqual(set(steps["planner_guest"]["data"]), common | {"guest_mode","guest_amount"})
            self.assertTrue(all(f"ev_plan_{k}" in data["entity"]["sensor"]
                                for k in ("status","energy","cost","checked","price_coverage")))

            self.assertEqual(set(data["selector"]["planner_price_format"]["options"]),
                             {"nordpool","explicit","raw_spot"})
            self.assertEqual(set(data["selector"]["planner_guest_mode"]["options"]), {"energy","duration"})
