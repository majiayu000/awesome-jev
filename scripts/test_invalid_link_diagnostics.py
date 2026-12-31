"""Malformed Markdown destinations must not abort the offline link audit."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class InvalidLinkDiagnosticsTests(unittest.TestCase):
    def check(self, english, chinese="", extra=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scripts = root / "scripts"
            scripts.mkdir()
            for name in ("check_repository.py", "markdown_destination.py"):
                shutil.copyfile(Path(__file__).with_name(name), scripts / name)
            for name in ("catalog/entries.json", "docs/data/entries.json"):
                path = root / name
                path.parent.mkdir(parents=True)
                path.write_text(
                    '[{"name":"Guide","site_url":"https://example.org"}]',
                    encoding="utf-8",
                )
            (root / "README.md").write_text(english, encoding="utf-8")
            (root / "README_zh.md").write_text(chinese, encoding="utf-8")
            for name, content in (extra or {}).items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(scripts / "check_repository.py")],
                capture_output=True, text=True, encoding="utf-8",
            )

    def test_malformed_host_does_not_hide_other_missing_links(self):
        for url in ("https://[broken/guide", "https://[not-an-ip]/guide"):
            with self.subTest(url=url):
                result = self.check(f"[bad]({url}) [missing](missing.md)", f"[bad]({url})")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(set(result.stderr.splitlines()), {
                    f"README.md: invalid link URL: {url}",
                    f"README_zh.md: invalid link URL: {url}",
                    "README.md: missing target missing.md",
                })

    def test_encoded_nul_path_does_not_hide_other_missing_links(self):
        result = self.check("[bad](guide%00.md) [missing](missing.md)")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            "README.md: invalid link path: guide%00.md",
            "README.md: missing target missing.md",
        })

    def test_valid_ip_literal_and_literal_percent_filename_still_work(self):
        ipv6 = "https://[2001:db8::1]/guide"
        result = self.check(
            f"[remote]({ipv6}) [local](guide%2500.md#start)",
            f"[remote]({ipv6})", {"guide%00.md": "# Start"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
