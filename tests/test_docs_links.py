"""Ensure local Markdown links still resolve after documentation reorganization."""

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(([^)]+)\)")


class DocumentationLinkTests(unittest.TestCase):
    def test_local_markdown_links_resolve(self):
        failures = []
        markdown_files = [ROOT / "README.md", ROOT / "DEVELOPMENT.md", ROOT / "CHANGELOG.md"]
        markdown_files.extend((ROOT / "docs").rglob("*.md"))

        for source in markdown_files:
            if not source.exists():
                continue
            for target in LINK.findall(source.read_text(encoding="utf-8")):
                target = target.strip().split(maxsplit=1)[0].strip("<>")
                if not target or target.startswith(("#", "http:", "https:", "mailto:", "data:")):
                    continue
                path = target.split("#", 1)[0].split("?", 1)[0]
                if not path:
                    continue
                resolved = (source.parent / path).resolve()
                if not resolved.exists():
                    failures.append(f"{source.relative_to(ROOT)} -> {target}")

        self.assertEqual([], failures, "Broken local Markdown links:\n" + "\n".join(failures))


if __name__ == "__main__":
    unittest.main()
