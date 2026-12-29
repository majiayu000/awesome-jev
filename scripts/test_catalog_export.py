"""The published current dataset follows the curated catalog, not the old JSON snapshots."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_site


class CatalogExportTests(unittest.TestCase):
    def test_empty_web_targets_are_not_dropped_from_catalog_rows(self):
        good = '[Guide](https://example.test/reference)'
        for empty in ('[Project]()', '[Project]( \t )', '[Project](<>)'):
            for links in (f'{empty} · {good}', f'{good} · {empty}'):
                with self.subTest(links=links):
                    fixture = {
                        "README_zh.md": "", "llms.txt": "",
                        "FULL.md": ('<a id="official"></a>\n## Official\n'
                                    f'| Project | Example. | {links} |\n'),
                    }
                    with patch.object(Path, "read_text", lambda path, *, encoding: fixture[path.name]):
                        with self.assertRaisesRegex(ValueError, r'^Invalid resource URL: $'):
                            build_site.build()

    def test_category_headings_use_visible_atx_titles(self):
        def render(heading):
            fixture = {
                "README_zh.md": "", "llms.txt": "",
                "FULL.md": f'<a id="official"></a>\n{heading}\n'
                           '| Guide | Example. | [Docs](https://example.test/docs) |\n',
            }
            with patch.object(Path, "read_text", lambda path, *, encoding: fixture[path.name]):
                return build_site.build()

        for heading, expected in (("## SDK ###", "SDK"), ("  ##\tC#\t## \t", "C#"),
                                  ("## C##", "C##"), ("## Tools # today", "Tools # today")):
            with self.subTest(heading=heading):
                outputs = render(heading)
                rows = json.loads(outputs["data/catalog.json"])["resources"]
                self.assertEqual(rows[0]["category"], expected)
                self.assertIn(f"<h1>{expected}</h1>", outputs["categories/official.html"])
                self.assertIn(f'<option value="official">{expected}</option>', outputs["index.html"])
        with self.assertRaisesRegex(ValueError, "Missing category title: official"):
            render("## ###")

    def test_category_title_preserves_literal_backslashes(self):
        for label in (r"Windows C:\Tools", r"CLI bin\new", r"Formats \1 & CSV"):
            with self.subTest(label=label):
                fixture = {
                    "README_zh.md": "", "llms.txt": "",
                    "FULL.md": (f'<a id="official"></a>\n## {label}\n'
                                '| Guide | Example. | [Docs](https://example.test/docs) |\n'),
                }
                with patch.object(Path, "read_text", lambda path, *, encoding: fixture[path.name]):
                    outputs = build_site.build()
                page = outputs["categories/official.html"]
                rendered = label.replace("&", "&amp;")
                self.assertIn(f"<title>Jev {rendered} — Awesome Jev</title>", page)
                self.assertIn(f'property="og:title" content="Jev {rendered} — Awesome Jev"', page)
                rows = json.loads(outputs["data/catalog.json"])["resources"]
                self.assertEqual(rows[0]["category"], label)

    def test_bracketed_pick_labels_supply_translations_and_coverage(self):
        # A resource name can contain literal brackets (nested or escaped).
        # A subsequent link or an unnamed item is not a curated primary pick.
        urls = {key: f"https://example.test/{key}"
                for key in ("plain", "nested", "escaped", "later", "empty")}
        summaries = {"plain": "普通说明", "nested": "括号说明", "escaped": "转义说明"}
        labels = {"plain": "[Atlas]", "nested": "[Atlas [CLI]]",
                  "escaped": r"[Atlas \[CLI\]]"}
        readme = "".join(f"- {label}({urls[key]}) - {summaries[key]}\n"
                         for key, label in labels.items())
        readme += f"- [Wrong] filler [Later]({urls['later']}) - 无关说明\n"
        readme += f"- []({urls['empty']}) - 无名说明\n"
        fixture = {
            "README_zh.md": readme,
            "FULL.md": '<a id="official"></a>\n## Official\n' + "".join(
                f"| {name} | Synthetic summary. | [Project]({url}) |\n"
                for name, url in urls.items()),
            "llms.txt": "",
        }
        expected = {key: summaries.get(key) for key in urls}
        with patch.object(Path, "read_text", lambda path, *, encoding: fixture[path.name]):
            outputs = build_site.build()
        observed = {row["name"]: row["description_zh"]
                    for row in json.loads(outputs["data/catalog.json"])["resources"]}
        self.assertEqual(observed, expected)
        for name in ("index.html", "categories/official.html"):
            with self.subTest(page=name):
                for summary in summaries.values():
                    self.assertIn(f'<p class="resource-zh" lang="zh-CN">{summary}</p>', outputs[name])
                self.assertNotIn("无关说明", outputs[name])
                self.assertNotIn("无名说明", outputs[name])
        self.assertEqual(build_site.chinese_descriptions(readme),
                         {urls[key]: summary for key, summary in summaries.items()})

    def test_unicode_separators_remain_inside_catalog_text(self):
        url = "https://example.test/guide"
        for separator in ("\u2028", "\u2029", "\u0085", " "):
            for field in ("description", "description_zh"):
                with self.subTest(separator=separator, field=field):
                    summary = "Before" + (separator if field == "description" else " ") + "After"
                    translated = "翻译" + (separator if field == "description_zh" else " ") + "文本"
                    fixture = {
                        "README_zh.md": f"- [Guide]({url}) - {translated}\n",
                        "FULL.md": (
                            '<a id="official"></a>\n\n## Official\n\n'
                            "| 项目或资源 | 说明 | 链接 |\n"
                            "| --- | --- | --- |\n"
                            f"| Guide | {summary} | [Docs]({url}) |\n"
                        ),
                        "llms.txt": "",
                    }
                    with patch.object(Path, "read_text", lambda path, *, encoding: fixture[path.name]):
                        outputs = build_site.build()
                    rows = json.loads(outputs["data/catalog.json"])["resources"]
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(rows[0]["description"], summary)
                    self.assertEqual(rows[0]["description_zh"], translated)
                    for page in ("index.html", "categories/official.html"):
                        self.assertIn(f"<p>{summary}</p>", outputs[page])
                        self.assertIn(f'<p class="resource-zh" lang="zh-CN">{translated}</p>', outputs[page])

    def test_markdown_line_endings_preserve_catalog_output(self):
        fixture = {
            "README_zh.md": "- [Guide](https://example.test/guide) - 翻译\n  文本\n",
            "FULL.md": (
                '<a id="official"></a>\n\n## Official\n\n'
                "| 项目或资源 | 说明 | 链接 |\n"
                "| --- | --- | --- |\n"
                "| Guide | Before After | [Docs](https://example.test/guide) |\n"
                "\n~~~\n"
                "| Example | Hidden | [Example](https://example.test/example) |\n"
                "~~~\n\n"
                "<pre>\n"
                "| Example | Hidden | [Example](https://example.test/example) |\n"
                "</pre>\n"
            ),
            "llms.txt": "",
        }
        expected = None
        for ending in ("\n", "\r\n", "\r"):
            with self.subTest(ending=ending):
                current = {name: text.replace("\n", ending) for name, text in fixture.items()}
                with patch.object(Path, "read_text", lambda path, *, encoding: current[path.name]):
                    outputs = build_site.build()
                rows = json.loads(outputs["data/catalog.json"])["resources"]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["description_zh"], "翻译 文本")
                if expected is None:
                    expected = outputs
                else:
                    self.assertEqual(outputs, expected)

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
