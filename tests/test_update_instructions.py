"""Check that post-update hard-reload help covers both supported doc locales."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class UpdateInstructionsTests(unittest.TestCase):
    def test_english_update_help_covers_platforms_and_restart_boundary(self):
        text = (ROOT / "README.md").read_text().lower()
        self.assertIn("after updating", text)
        self.assertIn("ctrl+f5", text)
        self.assertIn("ctrl+shift+r", text)
        self.assertIn("⌘+shift+r", text)
        self.assertIn("safari", text)
        self.assertIn("develop → empty caches", text)
        self.assertIn("⌘+r", text)
        self.assertIn("does not change home assistant", text)
        self.assertIn("restart ha", text)

    def test_swedish_install_help_covers_platforms_and_restart_boundary(self):
        text = (ROOT / "docs/guides/installation-sv.md").read_text().lower()
        self.assertIn("## efter uppdatering", text)
        self.assertIn("ctrl+f5", text)
        self.assertIn("ctrl+shift+r", text)
        self.assertIn("⌘+shift+r", text)
        self.assertIn("safari", text)
        self.assertIn("utvecklare → töm cacheminnen", text)
        self.assertIn("⌘+r", text)
        self.assertIn("ändrar inte", text)
        self.assertIn("starta om home assistant", text)


if __name__ == "__main__":
    unittest.main()
