"""Raw HTML examples must not become published catalog rows or translations."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import build_site


HEADER = '| 项目或资源 | 说明 | 链接 |\n| --- | --- | --- |\n'


def row(name):
    return f'| {name} | Fixture | [Docs](https://fixture.invalid/{name}) |\n'


def build(body, readme=''):
    catalog = '<a id="official"></a>\n## Resources\n\n' + HEADER + row('first') + '\n' + body
    files = {'FULL.md': catalog, 'README_zh.md': readme, 'llms.txt': ''}
    with patch.object(Path, 'read_text', lambda path, **_: files[path.name]):
        out = build_site.build()
    records = json.loads(out['data/catalog.json'])['resources']
    return out, records


class RawBlocks(unittest.TestCase):
    def test_raw_blocks_cannot_add_a_category_or_reassign_the_following_row(self):
        hidden = '<a id="apps"></a>\n## Draft section\n\n' + HEADER + row('draft')
        for tag in ('pre', 'script', 'style', 'textarea'):
            with self.subTest(tag=tag):
                out, records = build(f'  <{tag.upper()} class="example">\n\n{hidden}\n'
                                     f'</{tag}>\n\n' + HEADER + row('last'))
                self.assertEqual([(r['name'], r['category_id']) for r in records],
                                 [('first', 'official'), ('last', 'official')])
                self.assertNotIn('categories/apps.html', out)
                for key in ('index.html', 'categories/official.html'):
                    self.assertNotIn('https://fixture.invalid/draft', out[key])
                    self.assertIn('https://fixture.invalid/last', out[key])

    def test_raw_text_does_not_override_the_featured_translation(self):
        url = 'https://fixture.invalid/first'
        md = f'- [First]({url}) - 公开说明\n\n<textarea>\n\n- [Draft]({url}) - 示例文字\n</textarea>\n'
        out, records = build('', md)
        self.assertEqual(records[0]['description_zh'], '公开说明')
        self.assertNotIn('示例文字', out['index.html'])

    def test_unclosed_same_line_lookalike_and_alternate_end_conditions(self):
        for body, names in [
            ('<STYLE>\n\n' + HEADER + row('draft'), ['first']),
            ('<script type="text/plain">sample</SCRIPT>\n\n' + HEADER + row('last'), ['first', 'last']),
            ('<styles>\n\n' + HEADER + row('last'), ['first', 'last']),
            ('<script>\n\n' + HEADER + row('draft') + '</pre>\n\n' + HEADER + row('last'),
             ['first', 'last']),
            ('~~~\n<script>\n~~~\n\n' + HEADER + row('last'), ['first', 'last']),
        ]:
            with self.subTest(body=body):
                self.assertEqual([r['name'] for r in build(body)[1]], names)


if __name__ == '__main__':
    unittest.main()
