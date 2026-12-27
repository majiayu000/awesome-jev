"""Exercise the static catalog generator through its command-line entrypoint."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from shutil import copyfile


class CatalogPipesTests(unittest.TestCase):
    def build(self, row, separator="| --- | --- | --- |", header="| 项目或资源 | 说明 | 链接 |", *, check=False, translations=""):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "scripts").mkdir()
            (root / "catalog").mkdir()
            script = root / "scripts/build_site.py"
            for name in (script.name, "markdown_destination.py"):
                copyfile(Path(__file__).with_name(name), script.with_name(name))
            (root / "README_zh.md").write_text(translations, encoding="utf-8")
            (root / "llms.txt").write_text("", encoding="utf-8")
            (root / "catalog/FULL.md").write_text(
                '<a id="official"></a>\n\n'
                "## Official\n\n"
                f"{header}\n"
                f"{separator}\n"
                f"{row}\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, "-X", "utf8", str(script)] + (["--check"] if check else []),
                cwd=root, capture_output=True, text=True, encoding="utf-8", check=False,
            )
            pages = {
                path.name: path.read_text(encoding="utf-8")
                for path in (root / "docs").rglob("*.html")
            }
            return result, pages

    def test_escaped_pipes_are_printed_as_content(self):
        result, pages = self.build(
            r"| Jev \| Glossary | 文档 \| CLI options A \| B |"
            r" [Guide \| docs](https://example.org/jev) |"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(pages), {"index.html", "official.html"})
        for name, content in pages.items():
            with self.subTest(page=name):
                self.assertIn('<a href="https://example.org/jev">Jev | Glossary</a>', content)
                self.assertIn("<p>文档 | CLI options A | B</p>", content)
                self.assertIn('<a aria-label="Guide | docs：Jev | Glossary" href="https://example.org/jev">Guide | docs</a>', content)

    def test_resource_link_names_escape_quotes_and_ampersands(self):
        result, pages = self.build('| A & "B" | Fixture. | [Docs & tips](https://example.org/A) |')
        self.assertEqual(result.returncode, 0, result.stderr)
        for page, content in pages.items():
            self.assertIn('<a aria-label="Docs &amp; tips：A &amp; &quot;B&quot;" '
                          'href="https://example.org/A">Docs &amp; tips</a>', content, page)

    def test_inline_code_in_both_resource_descriptions(self):
        result, pages = self.build(
            "| Router | Use `router/<route>` or `` a`b `` & keep <aside> as text. |"
            " [Project](https://example.org/router) |",
            translations="- [Router](https://example.org/router) - 选择 `router/auto` 或 `a&b`。\n",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(pages), {"index.html", "official.html"})
        for name, content in pages.items():
            with self.subTest(page=name):
                self.assertIn("<p>Use <code>router/&lt;route&gt;</code> or <code>a`b</code>"
                              " &amp; keep &lt;aside&gt; as text.</p>", content)
                self.assertIn('<p class="resource-zh" lang="zh-CN">选择 '
                              '<code>router/auto</code> 或 <code>a&amp;b</code>。</p>', content)

    def test_literal_backticks_survive_next_to_real_code(self):
        result, pages = self.build(
            r"| Router | Literal \`tick and `code` then ``unclosed. Keep \\\\host. |"
            " [Project](https://example.org/router) |"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        for name, content in pages.items():
            self.assertIn("<p>Literal `tick and <code>code</code> then ``unclosed. Keep \\\\\\\\host.</p>",
                          content, name)

    def test_compact_row_survives_alongside_padded_row(self):
        result, pages = self.build(
            "| Existing | Padded row. | [Docs](https://example.org/old) |\n"
            "|Compact|Unpadded row.|[Docs](https://example.org/new)|",
            separator="|:---|:---:|---:|",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(pages), {"index.html", "official.html"})
        for name, content in pages.items():
            with self.subTest(page=name):
                for title, slug in (("Existing", "old"), ("Compact", "new")):
                    link = f'<h3><a href="https://example.org/{slug}">{title}</a>'
                    self.assertEqual(content.count(link), 1)

    def test_rows_without_outer_pipes_survive_alongside_bordered_rows(self):
        result, pages = self.build(
            "| Bordered | Kept. | [Docs](https://example.org/first) |\n"
            r"Unbordered | Choices A \| B. | [Docs](https://example.org/second)" "\n"
            "Mixed | Kept too. | [Docs](https://example.org/third) |",
            header="项目或资源 | 说明 | 链接", separator=":--- | :---: | ---:",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(set(pages), {"index.html", "official.html"})
        for content in pages.values():
            for slug in ("first", "second", "third"):
                self.assertEqual(content.count(f'<h3><a href="https://example.org/{slug}">'), 1)
            self.assertIn("<p>Choices A | B.</p>", content)

    def test_borderless_prose_outside_resource_table_does_not_create_cards(self):
        note = "An example | not a resource | [Docs](https://example.org/note)"
        for boundary in ("\n", "<!-- note -->\n", "```\nexample\n```\n", "### More | notes\n"):
            with self.subTest(boundary=boundary):
                result, pages = self.build(
                    "| First | Kept. | [Docs](https://example.org/first) |\n" + boundary + note
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                for content in pages.values():
                    self.assertNotIn("https://example.org/note", content)

    def test_resource_requires_both_a_name_and_description(self):
        for field, row in (
            ("name", "|   | Synthetic guide. | [Docs](https://example.org/guide) |"),
            ("description", "| Guide |  | [Docs](https://example.org/guide) |"),
        ):
            for check in (False, True):
                with self.subTest(field=field, check=check):
                    result, pages = self.build(row, check=check)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f"Missing resource {field}:", result.stderr)
                    self.assertIn(row, result.stderr)
                    self.assertFalse(pages)

    def test_duplicate_primary_resource_is_rejected_across_categories(self):
        url = "https://example.org/guide"
        rows = (f"| First | One entry. | [Guide]({url}) |\n"
                '\n<a id="apps"></a>\n## Apps\n'
                f"| Second | Another entry. | [Project]({url}) |")
        for check in (False, True):
            with self.subTest(check=check):
                result, pages = self.build(rows, check=check)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"Duplicate primary resource URL: {url}", result.stderr)
                self.assertIn("First (official)", result.stderr)
                self.assertIn("Second (apps)", result.stderr)
                self.assertFalse(pages)

    def test_unique_primary_urls_can_share_secondary_references(self):
        shared = "https://example.org/manual"
        rows = (f"| First | Guide. | [Guide]({shared}) |\n"
                f"| Second | Plugin. | [Plugin](https://example.org/A) · [Guide]({shared}) |\n"
                f"| Third | Other plugin. | [Plugin](https://example.org/a) · [Guide]({shared}) |")
        result, pages = self.build(rows)
        self.assertEqual(result.returncode, 0, result.stderr)
        for content in pages.values():
            self.assertEqual(content.count('<article class="card"'), 3)
            for resource in ('First', 'Second', 'Third'):
                self.assertEqual(content.count(f'<a aria-label="Guide：{resource}" href="{shared}">Guide</a>'), 1)

    def test_unescaped_extra_column_is_still_rejected(self):
        result, pages = self.build(r"| Jev | Glossary | A fourth field | [Guide](https://example.org/jev) |")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unexpected catalog row", result.stderr)
        self.assertFalse(pages)


    def test_blank_row_has_an_intentional_diagnostic(self):
        result, pages = self.build("| ")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ValueError: Unexpected catalog row:", result.stderr)
        self.assertNotIn("IndexError", result.stderr)
        self.assertFalse(pages)

if __name__ == "__main__":
    unittest.main()
