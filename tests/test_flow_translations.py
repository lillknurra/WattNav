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
