"""Inline HTML attributes are not Markdown link targets."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class InlineHtmlLinkTests(unittest.TestCase):
    def check(self, english, chinese=""):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / 'scripts/check_repository.py'
            script.parent.mkdir()
            for name in (script.name, 'markdown_destination.py'):
                shutil.copyfile(Path(__file__).with_name(name), script.with_name(name))
            for name in ('catalog/entries.json', 'docs/data/entries.json'):
                path = root / name
                path.parent.mkdir(parents=True)
                path.write_text('[{"name":"Sample","site_url":"https://example.org"}]', encoding='utf-8')
            (root / 'README.md').write_text(english, encoding='utf-8')
            (root / 'README_zh.md').write_text(chinese, encoding='utf-8')
            return subprocess.run([sys.executable, str(script)], capture_output=True, text=True)

    def test_only_visible_markdown_links_are_checked_next_to_valid_html_tags(self):
        for attrs in ('title="[Example](hidden.md)"',
                      "title='[Example](hidden.md)'",
                      'title="[Example](hidden.md) > label"',
                      'data-note=[Example](hidden.md)',
                      'title="[Example](hidden.md)" class="fixture" /'):
            with self.subTest(attrs=attrs):
                result = self.check(f'Intro <span {attrs}>label</span> [Real](visible.md)')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stderr.strip(), 'README.md: missing target visible.md')

    def test_attribute_text_does_not_create_a_bilingual_mismatch(self):
        url = 'https://example.org/visible'
        english = (f'Intro <span title="[Example](https://example.org/hidden)">label</span> '
                   f'[Real]({url})')
        result = self.check(english, f'[真实链接]({url})')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_surrounding_markdown_link_keeps_its_destination(self):
        result = self.check('[Outer <span title="[Example](hidden.md)">label</span>](visible.md)')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), 'README.md: missing target visible.md')

    def test_escaped_or_malformed_tags_do_not_hide_visible_markdown_links(self):
        for tag in ('<span [Example](hidden.md)>',
                    r'\<span title="[Example](hidden.md)">',
                    '<span title="[Example](hidden.md)'):
            with self.subTest(tag=tag):
                result = self.check(f'Intro {tag} label [Real](visible.md)')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(set(result.stderr.splitlines()), {
                    'README.md: missing target hidden.md',
                    'README.md: missing target visible.md',
                })

    def test_double_escape_and_code_span_preserve_the_existing_link_rules(self):
        for text in (r'Intro \\<span title="[Example](hidden.md)">label</span>',
                     'Intro ' + chr(96) + '<span title="[Example](hidden.md)">' + chr(96)):
            with self.subTest(text=text):
                result = self.check(text + ' [Real](visible.md)')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stderr.strip(), 'README.md: missing target visible.md')


if __name__ == '__main__':
    unittest.main()
