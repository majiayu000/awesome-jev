"""The published current dataset follows the curated catalog, not the old JSON snapshots."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CatalogExportTests(unittest.TestCase):
    def test_cli_publishes_curated_records_and_checks_for_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            for name in ("build_site.py", "markdown_destination.py"):
                shutil.copyfile(Path(__file__).with_name(name), root / "scripts" / name)
            (root / "catalog").mkdir()
            (root / "catalog/FULL.md").write_text(
                '<a id="official"></a>\n## 官方资料\n'
                '| Café | Use `Choice`. | [Docs](https://example.org/guide) · '
                '[Raw](https://example.org/raw?a=1&amp;b=2) |\n'
                '<a id="agents"></a>\n## Tools\n'
                '| Router | Select a queue. | [Code](https://example.org/router) |\n',
                encoding="utf-8")
            (root / "README_zh.md").write_text(
                '- [Guide](https://example.org/guide) - 官方说明。\n', encoding="utf-8")
            (root / "llms.txt").touch()
            archive = root / "docs/data/entries.json"
            archive.parent.mkdir(parents=True)
            archive.write_bytes(b'[{"name": "archived only"}]\n')
            cmd = [sys.executable, "scripts/build_site.py"]
            subprocess.run(cmd, cwd=root, check=True, capture_output=True)
            export = root / "docs/data/catalog.json"
            self.assertTrue(export.is_file(), "build must publish the current curated dataset")
            original = export.read_bytes()
            self.assertEqual(json.loads(original.decode("utf-8")), {
                "schema_version": 1, "resources": [
                    {"category_id": "official", "category": "官方资料", "name": "Café",
                     "description": "Use `Choice`.", "description_zh": "官方说明。",
                     "links": [{"label": "Docs", "url": "https://example.org/guide"},
                               {"label": "Raw", "url": "https://example.org/raw?a=1&b=2"}]},
                    {"category_id": "agents", "category": "Tools", "name": "Router",
                     "description": "Select a queue.", "description_zh": None,
                     "links": [{"label": "Code", "url": "https://example.org/router"}]},
                ]})
            export.write_text("{}\n", encoding="utf-8")
            stale = subprocess.run(cmd + ["--check"], cwd=root, capture_output=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn(b"data/catalog.json", stale.stderr)
            subprocess.run(cmd, cwd=root, check=True, capture_output=True)
            subprocess.run(cmd + ["--check"], cwd=root, check=True, capture_output=True)
            self.assertEqual(export.read_bytes(), original)
            self.assertEqual(archive.read_bytes(), b'[{"name": "archived only"}]\n')
