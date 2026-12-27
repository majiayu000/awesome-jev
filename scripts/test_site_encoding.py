"""The UTF-8 catalog must build even when Python defaults to another codec."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class SiteEncodingTests(unittest.TestCase):
    def test_build_and_check_use_utf8_for_catalog_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            (root / "catalog").mkdir()
            script = root / "scripts/build_site.py"
            for name in (script.name, "markdown_destination.py"):
                shutil.copyfile(Path(__file__).with_name(name), script.with_name(name))
            url = "https://example.org/guide"
            (root / "README_zh.md").write_text(
                f"- [Guide]({url}) - 中文说明\n", encoding="utf-8"
            )
            (root / "catalog/FULL.md").write_text(
                '<a id="official"></a>\n## 官方资料\n'
                f"| Café | Resource. | [Guide]({url}) |\n", encoding="utf-8"
            )
            (root / "llms.txt").write_text("资源目录\n", encoding="utf-8")
            # Avoid Python's automatic UTF-8 mode and locale coercion in a C locale.
            env = dict(os.environ, LC_ALL="C", PYTHONCOERCECLOCALE="0")
            cmd = [sys.executable, "-X", "utf8=0", str(script)]
            for args in ([], ["--check"]):
                result = subprocess.run(cmd + args, env=env, cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("index.html", "categories/official.html"):
                page = (root / "docs" / name).read_text(encoding="utf-8")
                self.assertIn("Café", page)
                self.assertIn("中文说明", page)
            self.assertEqual((root / "docs/llms.txt").read_text(encoding="utf-8"), "资源目录\n")


if __name__ == "__main__":
    unittest.main()
