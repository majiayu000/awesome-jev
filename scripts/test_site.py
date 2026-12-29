"""Offline checks for category discovery, preserved resources and page metadata."""
import json
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import urlsplit, unquote
import build_site


class Page(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.links, self.assets, self.ids, self.categories = [], [], set(), []
        self.category_labels = []
        self.directory_links = []
        self.cards_before_directory = []
        self.in_directory = False
        self.card_links = set()
        self.card_anchors = []
        self.anchor_text = None
        self.in_card = False
        self.canonical, self.h1 = None, 0
        self.feed(content)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        if tag == 'label' and attrs.get('for') == 'category':
            self.category_labels.append(attrs)
        if tag == 'nav' and 'category-directory' in attrs.get('class', '').split():
            self.in_directory = True
            self.cards_before_directory.append(len(self.categories))
        if tag == 'a':
            if self.in_directory:
                self.directory_links.append(attrs['href'])
            self.links.append(attrs.get('href', ''))
            if self.in_card:
                self.card_links.add(build_site.translation_key(attrs['href']))
                self.anchor_text = []
                self.card_anchors[-1].append((attrs, self.anchor_text))
        if tag == 'script' or tag == 'img':
            self.assets.append(attrs.get('src', ''))
        if tag == 'link' and attrs.get('rel') == 'stylesheet':
            self.assets.append(attrs['href'])
        if tag == 'link' and attrs.get('rel') == 'canonical':
            self.canonical = attrs['href']
        if tag == 'h1':
            self.h1 += 1
        if tag == 'article' and attrs.get('class') == 'card':
            self.categories.append(attrs['data-category'])
            self.in_card = True
            self.card_anchors.append([])

    def handle_data(self, text):
        if self.anchor_text is not None:
            self.anchor_text.append(text)

    def handle_endtag(self, tag):
        if tag == 'nav':
            self.in_directory = False
        if tag == 'a':
            self.anchor_text = None
        if tag == 'article':
            self.in_card = False


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = build_site.build()
        cls.pages = {name: Page(content) for name, content in cls.outputs.items() if name.endswith('.html')}

    def test_official_113_limitations_report_keeps_both_reading_formats(self):
        rows = json.loads(self.outputs['data/catalog.json'])['resources']
        web = 'https://docs.typesafe.ai/model-jaggedness/jev-1.13'
        formats = {web, web + '.md'}
        matches = [r for r in rows if any(link['url'] in formats for link in r['links'])]
        self.assertEqual(len(matches), 1, 'one limitations report, two reading formats')
        row, = matches
        self.assertEqual(row['category_id'], 'official')
        self.assertEqual(formats & {link['url'] for link in row['links']}, formats)
        self.assertIn('1.13', row['description'])
        self.assertIn('1.13', row['description_zh'])

    def test_catalog_rows_do_not_repeat_footer_destinations(self):
        rows = json.loads(self.outputs['data/catalog.json'])['resources']
        for row in rows:
            destinations = [build_site.translation_key(link['url']) for link in row['links']]
            self.assertEqual(len(set(destinations)), len(destinations), row['name'])

    def test_categories_preserve_every_resource_once(self):
        rows = json.loads(self.outputs['data/catalog.json'])['resources']
        expected = Counter((row['category_id'], row['links'][0]['url']) for row in rows)

        def resources(page):
            return Counter((category, anchors[0][0]['href'])
                           for category, anchors in zip(page.categories, page.card_anchors, strict=True))

        self.assertEqual(resources(self.pages['index.html']), expected)
        categories = Counter()
        for name, page in self.pages.items():
            if name != 'index.html':
                key = PurePosixPath(name).stem
                self.assertTrue(page.categories)
                self.assertEqual(set(page.categories), {key})
                categories.update(resources(page))
        self.assertEqual(categories, expected)

    @unittest.skipUnless(shutil.which("node"), "Node is required to exercise the catalog JavaScript")
    def test_pagination_focus(self):
        subprocess.run(["node", "--test", str(Path(__file__).with_name("test_pagination_focus.cjs"))],
                       check=True)

    def test_search_shortcut_hint_and_aria_match_on_every_catalog_page(self):
        for name in self.pages:
            with self.subTest(name=name):
                content = self.outputs[name]
                self.assertIn('id="q" aria-describedby="search-help" aria-keyshortcuts="Control+/"', content)
                self.assertIn('<kbd aria-hidden="true">Ctrl+/</kbd>', content)
                self.assertNotIn('<kbd aria-hidden="true">/</kbd>', content)

    def test_curated_reading_picks_are_available_on_catalog_cards(self):
        # The maintained pick format is "- [name](URL) - description". Other
        # links (navigation, historical updates, citations) aren't directory picks.
        root = build_site.ROOT
        picks = set()
        for path in [root / 'README.md', root / 'README_zh.md', *sorted((root / 'taxonomy').glob('*.md'))]:
            picks.update(build_site.chinese_descriptions(path.read_text(encoding='utf-8')))
        self.assertTrue(picks)
        category_links = set().union(*(page.card_links for name, page in self.pages.items()
                                      if name.startswith('categories/')))
        for scope, links in [('directory', self.pages['index.html'].card_links), ('category pages', category_links)]:
            with self.subTest(scope=scope):
                self.assertEqual(sorted(picks - links), [], 'Missing curated URLs from catalog cards')

    def test_resource_links_make_sense_in_a_list_of_links(self):
        # The heading names the resource. Every footer link should carry that
        # context when read on its own and retain its visible label for voice input.
        for page_name, page in self.pages.items():
            targets = {}
            for heading, *footers in page.card_anchors:
                resource = ''.join(heading[1])
                self.assertTrue(footers, resource)
                for attrs, chunks in footers:
                    label = ''.join(chunks)
                    name = attrs.get('aria-label', label)
                    self.assertTrue(name.startswith(label), (page_name, name, label))
                    self.assertIn(resource, name, (page_name, name, resource))
                    target = build_site.translation_key(attrs['href'])
                    self.assertEqual(targets.setdefault(name, target), target,
                                     (page_name, name, 'ambiguous link destination'))

    def test_static_category_directory_precedes_results_on_every_page(self):
        # With scripting disabled the filter buttons stay hidden and every card
        # is visible. A keyboard reader should get to all categories before
        # entering that long sequence of resource links.
        root = build_site.ROOT / 'docs'
        expected = {(root / name).resolve() for name in self.pages if name.startswith('categories/')}
        for name, page in self.pages.items():
            with self.subTest(name=name):
                self.assertEqual(page.cards_before_directory, [0],
                                 'expected one category directory before the first resource')
                parent = (root / name).parent
                self.assertCountEqual(((parent / link).resolve() for link in page.directory_links),
                                      expected)

    def test_category_picker_is_hidden_only_on_scoped_pages(self):
        for name, page in self.pages.items():
            with self.subTest(name=name):
                # Keep the select for shared search/reset logic; remove the redundant
                # focus stop on category pages, but retain the homepage mobile picker.
                self.assertIn('category', page.ids)
                self.assertEqual(len(page.category_labels), 1)
                self.assertEqual('hidden' in page.category_labels[0], name != 'index.html')

    def test_extra_categories_use_url_keys_on_each_platform(self):
        outputs = {'categories/agents.html': 'generated'}
        for path_type in (PurePosixPath, PureWindowsPath):
            with self.subTest(platform=path_type.__name__):
                docs = path_type('checkout', 'docs')
                known = docs / 'categories' / 'agents.html'
                obsolete = docs / 'categories' / 'former.html'
                self.assertEqual(build_site.unexpected_category_pages([known], docs, outputs), [])
                self.assertEqual(build_site.unexpected_category_pages([known, obsolete], docs, outputs),
                                 ['categories/former.html'])

    def test_canonicals_and_sitemap_cover_all_pages(self):
        locations = {node.text for node in ET.fromstring(self.outputs['sitemap.xml']).iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')}
        self.assertEqual(locations, {page.canonical for page in self.pages.values()})
        self.assertEqual(len(locations), len(self.pages))
        for name, page in self.pages.items():
            self.assertEqual(page.h1, 1, name)
            self.assertEqual(page.canonical, build_site.SITE + (name if name != 'index.html' else ''))

    def test_local_navigation_and_assets_resolve(self):
        root = (build_site.ROOT / 'docs').resolve()
        # Check raw file navigation too: no HTTP server supplies a directory index.
        radar = Page((root / 'radar.html').read_text(encoding='utf-8'))
        for name, page in {**self.pages, 'radar.html': radar}.items():
            for link in page.links + page.assets:
                parsed = urlsplit(link)
                if parsed.scheme or parsed.netloc:
                    continue
                path = ((root / name).parent / unquote(parsed.path)).resolve() if parsed.path else root / name
                relative = path.relative_to(root).as_posix()
                self.assertTrue(relative in self.outputs or path.is_file(), (name, link))
                if parsed.fragment and relative in self.pages:
                    self.assertIn(unquote(parsed.fragment), self.pages[relative].ids, (name, link))
        for name in self.pages:
            if name != 'index.html':
                self.assertIn(name, self.pages['index.html'].links)

    def test_chinese_learning_links_land_at_chinese_sections(self):
        home = self.pages['index.html']
        for relative in ('examples/README.md', 'guides/start.md'):
            with self.subTest(path=relative):
                self.assertIn(build_site.REPO + relative + '#中文', home.links)
                document = (build_site.ROOT / relative).read_text(encoding='utf-8')
                self.assertIn('## 中文', document.splitlines())

    def test_chinese_example_contains_the_offline_commands(self):
        document = (build_site.ROOT / 'examples/README.md').read_text(encoding='utf-8')
        sections = dict(line.split('\n', 1) for line in document.split('\n## ')[1:])
        commands = """```bash
python3 examples/ticket_routing.py
python3 examples/ticket_routing.py --threshold 0.99
python3 -m unittest discover -s examples -v
```"""
        for language in ('English', '中文'):
            with self.subTest(language=language):
                self.assertIn(commands, sections[language])

    def test_chinese_use_cases_are_in_static_html(self):
        home = self.outputs['index.html']
        self.assertIn('class="resource-zh" lang="zh-CN"', home)
        self.assertIn('浏览器自动化工具', home)
        self.assertIn('代码审查', home)
        for content in self.outputs.values():
            self.assertNotIn('__RESOURCE_CARDS__', content)
            self.assertNotIn('__CATEGORY_DIRECTORY__', content)


if __name__ == '__main__':
    unittest.main()
