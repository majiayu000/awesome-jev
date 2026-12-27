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
            for name in (script.name, "markdown_destination.py"):
                shutil.copyfile(Path(__file__).with_name(name), script.with_name(name))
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

    def test_local_targets_with_titles_are_still_checked(self):
        for title in ('"Guide"', "'Guide'", '(Guide)', r'"A \"quoted\" guide"'):
            with self.subTest(title=title):
                result = self.check(f"[Guide](missing.md {title})")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stderr.strip(), "README.md: missing target missing.md")

    def test_titled_badge_and_outer_target_are_both_checked(self):
        result = self.check('[![Checks](missing.svg "Status image")](absent.md "Open checks")')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            "README.md: missing target missing.svg", "README.md: missing target absent.md",
        })

    def test_readme_parity_compares_destinations_not_localized_titles(self):
        english = '[Guide](https://example.org/start "Open guide")'
        matching = "[指南](https://example.org/start '打开指南')"
        self.assertEqual(self.check(english, matching).returncode, 0)
        result = self.check(english, matching.replace("/start", "/other"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("README language mismatch: https://example.org/start", result.stderr)
        self.assertIn("README language mismatch: https://example.org/other", result.stderr)

    def test_titled_heading_link_uses_its_visible_label_for_the_anchor(self):
        result = self.check("[go](README_zh.md#quick-start)",
                            '## [Quick start](README.md "Open the guide")')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_plain_http_project_links_are_compared_across_readmes(self):
        link = 'http://example.org/start'
        self.assertEqual(self.check(f'[Guide]({link})', f'[指南]({link})').returncode, 0)
        result = self.check(f'[Guide]({link})', '[指南](http://example.org/other)')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README language mismatch: http://example.org/start',
            'README language mismatch: http://example.org/other',
        })

    def test_scheme_case_is_ignored_but_scheme_and_path_still_matter(self):
        https = 'https://example.org/Guide'
        self.assertEqual(self.check(f'[Guide](HTTPS://example.org/Guide)', f'[指南]({https})').returncode, 0)
        result = self.check('[Guide](HTTP://example.org/Guide)', '[指南](https://example.org/guide)')
        self.assertEqual(set(result.stderr.splitlines()), {
            'README language mismatch: http://example.org/Guide',
            'README language mismatch: https://example.org/guide',
        })
