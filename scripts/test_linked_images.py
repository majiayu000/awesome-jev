"""Exercise the contributor check with the linked badge used in both READMEs."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class LinkedImageTests(unittest.TestCase):
    def check(self, english, chinese=""):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            script = root / "scripts/check_repository.py"
            script.parent.mkdir()
            shutil.copyfile(Path(__file__).with_name(script.name), script)
            for name in ("catalog/entries.json", "docs/data/entries.json"):
                path = root / name
                path.parent.mkdir(parents=True)
                path.write_text('[{"name":"Guide","site_url":"https://example.org"}]', encoding="utf-8")
            (root / "README.md").write_text(english, encoding="utf-8")
            (root / "README_zh.md").write_text(chinese, encoding="utf-8")
            (root / "badge.svg").touch()
            return subprocess.run([sys.executable, str(script)], capture_output=True, text=True)

    def test_workflow_target_must_match_across_languages(self):
        badge = "[![Checks](https://example.org/badge.svg)]"
        result = self.check(badge + "(https://example.org/current)", badge + "(https://example.org/old)")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("README language mismatch: https://example.org/current", result.stderr)
        self.assertIn("README language mismatch: https://example.org/old", result.stderr)

    def test_local_link_around_an_image_is_checked(self):
        result = self.check("[![Checks](badge.svg)](missing.md)")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing target missing.md", result.stderr)

    def test_image_itself_is_still_checked(self):
        result = self.check("[![Checks](missing.svg)](README_zh.md)")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing target missing.svg", result.stderr)

    def test_valid_badge_and_adjacent_link(self):
        result = self.check("[![Checks](badge.svg)](README_zh.md) [next](README.md)")
        self.assertEqual(result.returncode, 0, result.stderr)
