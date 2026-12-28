"""A retired category must not silently survive a successful site build."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ObsoleteCategoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.script = self.root / 'scripts/build_site.py'
        self.script.parent.mkdir()
        for name in (self.script.name, "markdown_destination.py"):
            shutil.copyfile(Path(__file__).with_name(name), self.script.with_name(name))
        for name in ('README_zh.md', 'llms.txt'):
            (self.root / name).touch()
        self.catalog = self.root / 'catalog/FULL.md'
        self.catalog.parent.mkdir()
        self.official = '<a id="official"></a>\n## Official\n| Guide | Demo. | [Guide](https://example.org/guide) |\n'
        self.agents = '<a id="agents"></a>\n## Agents\n| Tool | Demo. | [Tool](https://example.org/tool) |\n'
        self.catalog.write_text(self.official + self.agents, encoding='utf-8')
        self.docs = self.root / 'docs'

    def run_builder(self, *args):
        return subprocess.run([sys.executable, str(self.script), *args], cwd=self.root,
                              capture_output=True, text=True, encoding='utf-8')

    def test_removed_category_blocks_check_and_build_without_modifying_outputs(self):
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.catalog.write_text(self.official, encoding='utf-8')
        before = {p: p.read_bytes() for p in self.docs.rglob('*') if p.is_file()}
        retired = self.docs / 'categories/agents.html'
        self.assertIn(retired, before)
        for args in (('--check',), ()):
            with self.subTest(args=args):
                result = self.run_builder(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('docs/categories/agents.html', result.stderr)
                self.assertIn('remove or relocate', result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertEqual({p: p.read_bytes() for p in self.docs.rglob('*') if p.is_file()}, before)

        retired.rename(self.root / 'saved-agents.html')
        for args in ((), ('--check',)):
            result = self.run_builder(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('categories/agents.html', (self.docs / 'sitemap.xml').read_text(encoding='utf-8'))

    def test_homepage_shortcuts_follow_published_categories(self):
        # Official has no curated shortcut. Agents has both a topic tile and
        # a next step; neither should outlive its generated page.
        for catalog, agents_present in ((self.official + self.agents, True),
                                        (self.official, False)):
            with self.subTest(agents_present=agents_present):
                self.catalog.write_text(catalog, encoding='utf-8')
                if not agents_present:
                    (self.docs / 'categories/agents.html').unlink()
                for args in ((), ('--check',)):
                    result = self.run_builder(*args)
                    self.assertEqual(result.returncode, 0, result.stderr)
                home = (self.docs / 'index.html').read_text(encoding='utf-8')
                targets = re.findall(r'href="(categories/[^"]+\.html)"', home)
                missing = sorted({target for target in targets if not (self.docs / target).is_file()})
                self.assertEqual(missing, [])
                self.assertEqual(home.count('href="categories/agents.html"'), 3 if agents_present else 0)
                self.assertEqual('class="topic-strip shell"' in home, agents_present)
                self.assertIn('设计回退与路由</a>。</p>', home)
                self.assertNotIn(' · 。', home)

    def test_resources_require_an_anchored_category_heading(self):
        official_row = self.official.splitlines(keepends=True)[-1]
        agents_row = self.agents.splitlines(keepends=True)[-1]
        for broken in (
            '## Official\n' + official_row + self.agents,  # used to drop the first row
            self.official + '## Agents\n' + agents_row,  # used to reclassify it as official
            self.official + '<a id="agents"></a>\n' + agents_row,  # anchor but no title
            self.official + '# Appendix\n' + agents_row,  # H1 ends the active category
            self.official + '<a id="agents"></a>\n# Part Two\n## Notes\n' + agents_row,
        ):
            with self.subTest(catalog=broken):
                self.catalog.write_text(broken, encoding='utf-8')
                for args in ((), ('--check',)):
                    result = self.run_builder(*args)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Resource row needs a category anchor and heading', result.stderr)
                    self.assertFalse(self.docs.exists())

    def test_duplicate_category_id_cannot_merge_two_sections(self):
        self.catalog.write_text(self.official + self.agents.replace('id="agents"', 'id="official"'),
                                encoding='utf-8')
        result = self.run_builder()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Duplicate category id: official', result.stderr)
        self.assertFalse(self.docs.exists())

    def test_unanchored_intro_and_subheading_preserve_category_pages(self):
        source = ('## Directory\n| Term | Meaning |\n| --- | --- |\n| API | Interface |\n' +
                  self.official.replace('| Guide', '### Getting started\n| Guide') +
                  '## More about the catalog\nIntroductory prose.\n# Part Two\n' + self.agents)
        self.catalog.write_text(source, encoding='utf-8')
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        official = (self.docs / 'categories/official.html').read_text(encoding='utf-8')
        self.assertIn('<h1>Official</h1>', official)
        self.assertIn('https://example.org/guide', official)
        self.assertNotIn('https://example.org/tool', official)

    def test_normal_rebuild_still_repairs_a_stale_expected_page(self):
        result = self.run_builder()
        self.assertEqual(result.returncode, 0, result.stderr)
        home = self.docs / 'index.html'
        home.write_text('stale', encoding='utf-8')
        check = self.run_builder('--check')
        self.assertNotEqual(check.returncode, 0)
        self.assertIn('index.html', check.stderr)
        self.assertIn('Run python3 scripts/build_site.py', check.stderr)
        for args in ((), ('--check',)):
            result = self.run_builder(*args)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
