"""Hidden Markdown blocks must not become published resources or translations."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest


class CatalogFenceTests(unittest.TestCase):
    def build(self, catalog, readme, *, expected_names=None):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            script = root / 'scripts/build_site.py'
            script.parent.mkdir()
            for name in (script.name, "markdown_destination.py"):
                shutil.copyfile(Path(__file__).with_name(name), script.with_name(name))
            (root / 'catalog').mkdir()
            (root / 'catalog/FULL.md').write_text(catalog, encoding='utf-8')
            (root / 'README_zh.md').write_text(readme, encoding='utf-8')
            (root / 'llms.txt').touch()
            subprocess.run([sys.executable, str(script)], check=True, capture_output=True)
            docs = root / 'docs'
            if expected_names is not None:
                resources = json.loads((docs / 'data/catalog.json').read_text(encoding='utf-8'))['resources']
                self.assertEqual([row['name'] for row in resources], expected_names)
            return {p.relative_to(docs).as_posix(): p.read_text(encoding='utf-8')
                    for p in docs.rglob('*.html')}

    def test_fenced_table_neither_adds_a_card_nor_changes_category(self):
        header = '| 项目或资源 | 说明 | 链接 |\n| --- | --- | --- |\n'
        def row(name):
            return f'| {name} | Fixture. | [Docs](https://example.org/{name}) |\n'
        for fence in ('````', '~~~~'):
            with self.subTest(fence=fence):
                catalog = ('<a id="official"></a>\n## Official\n' + header + row('first')
                           + f'\n   {fence}markdown\n' + fence[:3] + '\n'
                           + '<a id="apps"></a>\n## Example\n' + header + row('example')
                           + f'{fence} text\n' + row('still-example')
                           + fence + fence[0] + '  \n\n' + header + row('last'))
                pages = self.build(catalog, '')
                self.assertEqual(set(pages), {'index.html', 'categories/official.html'})
                for page in pages.values():
                    self.assertIn('https://example.org/first', page)
                    self.assertIn('https://example.org/last', page)
                    self.assertNotIn('https://example.org/example', page)
                    self.assertNotIn('https://example.org/still-example', page)

    def test_list_item_fences_keep_examples_out_and_following_categories_in(self):
        header = '| 项目或资源 | 说明 | 链接 |\n| --- | --- | --- |\n'
        def row(name):
            return f'| {name} | Fixture. | [Docs](https://example.test/{name}) |\n'
        for marker, fence, close in (('- ', '```', True), ('1. ', '~~~~', True),
                                     ('+ ', '~~~', False)):
            with self.subTest(marker=marker, fence=fence, close=close):
                indent = ' ' * len(marker)
                sample = marker + fence + 'markdown\n' + indent + row('draft')
                if close:
                    sample += indent + fence + '\n'
                catalog = ('<a id="official"></a>\n## Official\n\n' + header + row('first')
                           + '\n' + sample + '\n<a id="apps"></a>\n## Apps\n\n' + header + row('last'))
                pages = self.build(catalog, '', expected_names=['first', 'last'])
                self.assertIn('https://example.test/first', pages['categories/official.html'])
                self.assertIn('https://example.test/last', pages['categories/apps.html'])
                self.assertNotIn('https://example.test/draft', pages['index.html'])

    def test_fenced_translation_does_not_override_real_description(self):
        url = 'https://example.org/handbook'
        catalog = (f'<a id="official"></a>\n## Official\n'
                   f'| Handbook | Fixture. | [Docs]({url}) |\n')
        readme = (f'- [Handbook]({url}) - 真实用途\n\n'
                  f'~~~markdown\n- [Example]({url}) - 示例说明\n')
        for page in self.build(catalog, readme).values():
            self.assertIn('<p class="resource-zh" lang="zh-CN">真实用途</p>', page)
            self.assertNotIn('示例说明', page)

    def test_commented_resources_and_translations_are_not_published(self):
        def row(name):
            return f'| {name} | Fixture. | [Docs](https://example.org/{name}) |\n'
        catalog = ('<a id="official"></a>\n## Official\n' + row('first')
                   + '\n   <!-- pending review\n' + row('withdrawn')
                   + '<a id="apps"></a>\n## Hidden category\n~~~\n-->\n'
                   + row('last'))
        readme = ('- [First](https://example.org/first) - 公开说明\n'
                  '<!-- editorial draft\n'
                  '- [Draft](https://example.org/first) - 暂不发布\n-->\n')
        pages = self.build(catalog, readme)
        self.assertEqual(set(pages), {'index.html', 'categories/official.html'})
        for name, page in pages.items():
            with self.subTest(page=name):
                self.assertNotIn('https://example.org/withdrawn', page)
                self.assertNotIn('暂不发布', page)
                self.assertIn('公开说明', page)
                self.assertIn('https://example.org/first', page)
                self.assertIn('https://example.org/last', page)

    def test_comment_delimiters_inside_fences_cannot_hide_later_resources(self):
        catalog = ('<a id="official"></a>\n## Official\n'
                   '~~~md\n<!--\n~~~\n'
                   '<!-- standalone note -->\n'
                   '| Visible | Fixture. | [Docs](https://example.org/visible) |\n'
                   '<!-- unclosed draft\n'
                   '| Draft | Fixture. | [Docs](https://example.org/draft) |\n')
        for page in self.build(catalog, '').values():
            self.assertIn('https://example.org/visible', page)
            self.assertNotIn('https://example.org/draft', page)

    def test_preformatted_examples_are_not_catalog_source(self):
        def row(name):
            return f'| {name} | Fixture. | [Docs](https://example.test/{name}) |\n'
        heading = '<a id="official"></a>\n## Official\n\n'
        hidden = (row('sample') + '<a id="apps"></a>\n## Example\n' + row('draft'))
        cases = (
            ('raw block', '<pre>\n' + hidden + '</pre>', ['first', 'last']),
            ('literal delimiters', '   <PrE class="example">\n~~~\n<!--\n' + hidden + '</pRE>',
             ['first', 'last']),
            ('unclosed block', '<pre>\n' + hidden, ['first']),
            ('same-line block', '<pre>example</pre>', ['first', 'last']),
            ('inside code fence', '~~~\n<pre>\n' + hidden + '~~~', ['first', 'last']),
            ('inside comment', '<!--\n<pre>\n' + hidden + '-->', ['first', 'last']),
            ('lookalike tag', '<prefix>\n\n' + row('sample'), ['first', 'sample', 'last']),
        )
        for case, example, expected in cases:
            with self.subTest(case=case):
                catalog = heading + row('first') + '\n' + example + '\n\n' + row('last')
                pages = self.build(catalog, '', expected_names=expected)
                self.assertEqual(set(pages), {'index.html', 'categories/official.html'})
                for page in pages.values():
                    for name in ('first', 'sample', 'draft', 'last'):
                        card = f'<h3><a href="https://example.test/{name}">{name}</a>'
                        self.assertEqual(card in page, name in expected)

    def test_preformatted_translation_does_not_replace_real_use_case(self):
        first, last = 'https://example.test/first', 'https://example.test/last'
        catalog = ('<a id="official"></a>\n## Official\n\n'
                   f'| First | Fixture. | [Docs]({first}) |\n'
                   f'| Last | Fixture. | [Docs]({last}) |\n')
        readme = (f'- [First]({first}) - 真实用途\n\n'
                  f'<pre>\n- [Draft]({first}) - 示例说明\n~~~\n</pre>\n\n'
                  f'- [Last]({last}) - 后续说明\n')
        for page in self.build(catalog, readme, expected_names=['First', 'Last']).values():
            self.assertIn('<p class="resource-zh" lang="zh-CN">真实用途</p>', page)
            self.assertIn('<p class="resource-zh" lang="zh-CN">后续说明</p>', page)
            self.assertNotIn('示例说明', page)
