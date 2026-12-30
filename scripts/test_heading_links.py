"""Run the contributor checker on headings containing Markdown links."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class HeadingLinkTests(unittest.TestCase):
    def check(self, heading, links, html=None):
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
            (root / "README.md").write_text(links, encoding="utf-8")
            (root / "README_zh.md").write_text(heading, encoding="utf-8")
            if html is not None:
                (root / "docs/index.html").write_text(html, encoding="utf-8")
            return subprocess.run([sys.executable, str(script)], capture_output=True,
                                  text=True, encoding="utf-8")

    def test_rendered_label_and_duplicate_numbering(self):
        result = self.check("## [Quick start](README.md)\n## Quick start\n",
                            "[first](README_zh.md#quick-start) [second](README_zh.md#quick-start-1)")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_destination_does_not_contribute_to_the_slug(self):
        result = self.check("## [Guide](README.md)\n", "[wrong](README_zh.md#guidereadmemd)")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing anchor README_zh.md#guidereadmemd", result.stderr)

    def test_labels_inside_indented_and_closed_headings(self):
        result = self.check("  ###  使用 [CLI](README.md) 和 [SDK](README.md) ###\n",
                            "[guide](README_zh.md#使用-cli-和-sdk)")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_plain_heading_and_explicit_anchor(self):
        result = self.check('## C#\n<a id="guide"></a>\n',
                            "[language](README_zh.md#c) [guide](README_zh.md#guide)")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_custom_ids_do_not_reserve_heading_suffixes(self):
        for markup in ('<a id="setup"></a>\n## Setup\n', '## Setup\n<a id="setup"></a>\n'):
            with self.subTest(markup=markup):
                result = self.check(markup, '[first](README_zh.md#setup) [absent](README_zh.md#setup-1)')
                self.assertEqual(result.stderr.strip(), 'README.md: missing anchor README_zh.md#setup-1')
                self.assertNotEqual(result.returncode, 0)

    def test_real_duplicate_headings_keep_their_own_numbering(self):
        markup = '<a id="setup-1"></a>\n## Setup\n## Setup\n<a id="manual"></a>\n'
        links = ' '.join(f'[jump](README_zh.md#{target})' for target in ('setup', 'setup-1', 'manual'))
        result = self.check(markup, links)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.check(markup, links + ' [absent](README_zh.md#setup-2)')
        self.assertEqual(result.stderr.strip(), 'README.md: missing anchor README_zh.md#setup-2')
        self.assertNotEqual(result.returncode, 0)

    def test_documented_named_anchors_and_element_ids_are_fragment_targets(self):
        markup = ("Before <a NAME='setup'></a> after.\n"
                  "<span title='example > here' ID = \"步骤\"></span>\n"
                  "<a id='one' name='two'></a> <a name='solo'></a>\n## Setup\n")
        links = ' '.join(f'[jump](README_zh.md#{target})'
                         for target in ('setup', '步骤', 'one', 'two', 'solo'))
        result = self.check(markup, links)
        self.assertEqual(result.returncode, 0, result.stderr)
        missing = self.check(markup, '[absent](README_zh.md#setup-1)')
        self.assertEqual(missing.stderr.strip(), 'README.md: missing anchor README_zh.md#setup-1')

    def test_only_real_fragment_attributes_supply_targets(self):
        markup = ("<span data-id='data-only' name='non-anchor'></span>\n"
                  "<a title=\"id='inside-title'\">sample</a>\n"
                  "Literal id='prose' and `<a name='sample'></a>`.\n"
                  "A ``sample\n<a name='continued'></a>`` spans two lines.\n"
                  "Inline <!-- <a id='comment'></a> --> comment.\n"
                  r"\<a id='escaped'></a>")
        names = ('data-only', 'non-anchor', 'inside-title', 'prose', 'sample', 'continued', 'comment', 'escaped')
        links = ' '.join(f'[jump](README_zh.md#{name})' for name in names)
        result = self.check(markup, links)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()),
                         {f'README.md: missing anchor README_zh.md#{name}' for name in names})

    def test_hidden_blocks_cannot_complete_split_html_anchors(self):
        for block in ('~~~md\nexample\n~~~', '<!-- one line -->', '<!-- open\nclosed -->'):
            with self.subTest(block=block):
                markup = ('Before <span\n' + block + '\nid="ghost">text</span>.\n'
                          'A real <a\nname="real"></a> stays in one paragraph.\n'
                          '## Setup\n' + block + '\n## Setup\n')
                links = ' '.join(f'[jump](README_zh.md#{name})'
                                 for name in ('ghost', 'real', 'setup', 'setup-1'))
                result = self.check(markup, links)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stderr.strip(), 'README.md: missing anchor README_zh.md#ghost')

    def test_published_html_fragments(self):
        html = ('<h2 id="章节">Guide</h2><a name="legacy"></a>'
                '<!-- <a id="old"></a> --><script>const sample = \'<a id="fake">\';</script>')
        good = ('%E7%AB%A0%E8%8A%82', 'legacy', 'TOP', ':~:text=Guide', 'legacy:~:text=Guide')
        bad = ('Legacy', 'old', 'fake', 'missing:~:text=Guide')
        links = ' '.join(f'[jump](docs/index.html#{fragment})' for fragment in (*good, *bad))
        result = self.check('', links, html)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()),
                         {f'README.md: missing anchor docs/index.html#{fragment}' for fragment in bad})
