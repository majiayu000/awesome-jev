"""Run the contributor check against a tiny, offline Markdown repository."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class RepositoryLinkTests(unittest.TestCase):
    def check(self, text, extra_files=None):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / 'scripts/check_repository.py'
            script.parent.mkdir()
            for name in (script.name, "markdown_destination.py"):
                shutil.copyfile(Path(__file__).with_name(name), script.with_name(name))
            for name in ('catalog/entries.json', 'docs/data/entries.json'):
                path = root / name
                path.parent.mkdir(parents=True)
                path.write_text('[{"name":"Sample","site_url":"https://example.org"}]', encoding='utf-8')
            (root / 'README.md').write_text(text, encoding='utf-8')
            (root / 'README_zh.md').write_text('', encoding='utf-8')
            for name, content in (extra_files or {}).items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding='utf-8')
            return subprocess.run([sys.executable, str(script)], capture_output=True, text=True)

    def test_example_links_do_not_require_files_or_translations(self):
        for fence in ('````', '~~~'):
            with self.subTest(fence=fence):
                result = self.check(f'  {fence}md\n```\n[example](absent.md)\n'
                                    f'[sample](https://example.org)\n{fence}   \n')
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_same_line_code_spans_are_not_links_or_translation_targets(self):
        text = ('Use `[local](sample.md)` and ``a ` [external](https://example.org/demo)``.\n'
                'Then read [the `] example` guide](visible.md).\n')
        ok = self.check(text, {'visible.md': '# Guide'})
        self.assertEqual(ok.returncode, 0, ok.stderr)
        result = self.check(text)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), 'README.md: missing target visible.md')

    def test_unmatched_and_escaped_backticks_do_not_hide_links(self):
        result = self.check('An unmatched `` then ` [first](first.md)\n'
                            r'An escaped \` before [second](second.md) and ` later')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing target first.md', 'README.md: missing target second.md',
        })

    def test_commented_links_do_not_require_files_or_translations(self):
        text = ('   <!-- [old](missing.md) -->\n'
                '<!-- review notes\n[external](https://example.org/draft)\n'
                '~~~\n-->\n[visible](missing-visible.md)\n')
        result = self.check(text)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), 'README.md: missing target missing-visible.md')

    def test_comment_cannot_supply_an_anchor(self):
        result = self.check('[go](#archived) [go](#retired)\n'
                            '<!-- withdrawn section\n## Archived\n<a id="retired"></a>\n-->\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing anchor #archived', 'README.md: missing anchor #retired',
        })

    def test_comment_opener_inside_fence_does_not_hide_visible_links(self):
        result = self.check('```md\n<!--\n```\n[visible](missing-visible.md)\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), 'README.md: missing target missing-visible.md')

    def test_examples_cannot_supply_real_anchors(self):
        result = self.check('```md\n# Demo\n<a id="sample"></a>\n```\n'
                            '[go](#demo) [go](#sample)\n')
        self.assertIn('missing anchor #demo', result.stderr)
        self.assertIn('missing anchor #sample', result.stderr)
        self.assertNotEqual(result.returncode, 0)

    def test_only_a_matching_close_resumes_prose(self):
        result = self.check('~~~~\n~~~\n[input](one.md)\n~~~~ text\n'
                            '[input](two.md)\n~~~~~\t\n[real](missing.md)\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), 'README.md: missing target missing.md')

    def test_repository_root_links_work_from_nested_markdown(self):
        result = self.check('[guide](/guides/setup%20notes.md#start)', {
            'guides/setup notes.md': '# Start',
            'guides/nested.md': '[readme](/README.md) [guide](/guides/setup%20notes.md#start)',
        })
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_root_relative_links_still_check_missing_files_and_anchors(self):
        result = self.check('[missing](/missing.md) [anchor](/guides/notes.md#missing)', {
            'guides/notes.md': '# Start',
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing target /missing.md',
            'README.md: missing anchor /guides/notes.md#missing',
        })

    def test_repository_links_cannot_escape_the_checkout(self):
        result = self.check('[up](../) [root up](/../)')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: outside repository: ../',
            'README.md: outside repository: /../',
        })

    def test_nested_maintained_documents_check_their_own_links(self):
        path = 'guides/setup/linux.md'
        files = {path: '[read](../../README.md) [step](next.md#start)',
                 'guides/setup/next.md': '# Start'}
        result = self.check(f'[setup]({path})', files)
        self.assertEqual(result.returncode, 0, result.stderr)

        files[path] += ' [missing](missing.md) [anchor](next.md#absent)'
        result = self.check(f'[setup]({path})', files)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            f'{Path(path)}: missing target missing.md',
            f'{Path(path)}: missing anchor next.md#absent',
        })

    def test_historical_research_stays_outside_the_maintained_scan(self):
        result = self.check('', {'research/archived/note.md': '[old](missing.md)'})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_nested_pages_markdown_resolves_the_project_mount(self):
        result = self.check('', {
            'docs/radar/week.md': ('[catalog](/awesome-jev/data/catalog.json?format=json) '
                                   '[sources](/awesome-jev/Source%20notes.md#sources) '
                                   '[home](/awesome-jev/) [home](/awesome-jev) '
                                   '[catalog](/archive/../awesome-jev/data/catalog.json)'),
            'docs/data/catalog.json': '[]',
            'docs/Source notes.md': '# Sources',
        })
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_project_mount_checks_missing_files_anchors_and_scope(self):
        targets = [('missing target', '/awesome-jev/absent.md'),
                   ('missing anchor', '/awesome-jev/sources.md#absent'),
                   ('outside published docs:', '/awesome-jev-other/sources.md'),
                   ('outside published docs:', '/sources.md')]
        result = self.check('', {
            'docs/sources.md': '# Sources',
            'docs/radar/week.md': ' '.join(f'[read]({url})' for _, url in targets),
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            f'{Path("docs/radar/week.md")}: {message} {url}' for message, url in targets
        })

    def test_published_markdown_reports_missing_local_targets(self):
        result = self.check('', {
            'docs/SOURCE.md': '[missing](overview.md)',
            'docs/radar/week.md': '[missing](../taxonomy/sample.md)',
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'{Path("docs/SOURCE.md")}: missing target overview.md', result.stderr)
        self.assertIn(f'{Path("docs/radar/week.md")}: missing target ../taxonomy/sample.md', result.stderr)

    def test_published_markdown_cannot_link_outside_the_site_with_a_relative_path(self):
        result = self.check('', {
            'docs/radar/week.md': '[repo-only](../../taxonomy/sample.md)',
            'taxonomy/sample.md': '# Sample',
        })
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('outside published docs: ../../taxonomy/sample.md', result.stderr)

    def test_published_markdown_links_to_local_anchors_and_absolute_sources(self):
        result = self.check('', {
            'docs/radar/week.md': '[local](../SOURCE.md#sources) [repo](https://example.org/repo)',
            'docs/SOURCE.md': '# Sources',
        })
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_checks_local_and_external_destinations_after_horizontal_padding(self):
        result = self.check('[broken]( missing.md ) [guide](\t<guide notes.md#absent> "Guide") '
                            '[web](  https://example.org/docs ) [not a link](two words.md)',
                            {'guide notes.md': '# Start'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing target missing.md',
            'README.md: missing anchor guide notes.md#absent',
            'README language mismatch: https://example.org/docs',
        })

    def test_follow_wrapped_destinations_without_crossing_paragraphs(self):
        result = self.check(
            '[broken]( \n  missing.md)\n\n[guide](\n<guide notes.md#absent> "Guide")\n\n'
            '[web](\n\thttps://example.org/docs)\n\n[blank](\n \t\nmissing-again.md)\n\n'
            '[quote](\n>not-a-link.md)\n\n[block](\n<div>)\n\n'
            '[list](\n1. "not a title")\n\n[heading](\n# "not a title")\n',
            {'guide notes.md': '# Start'},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing target missing.md',
            'README.md: missing anchor guide notes.md#absent',
            'README language mismatch: https://example.org/docs',
        })

    def test_wrapped_angle_destinations_distinguish_raw_html_starts(self):
        # Type-1 raw HTML blocks accept opening tags only and do not accept
        # a self-closing suffix. HTML tag recognition is ASCII-insensitive.
        for target in ('pre/', 'script/', 'style/', 'textarea/',
                       '/pre', '/script', '/style', '/textarea',
                       'ſcript', '![cdata['):
            with self.subTest(target=target):
                result = self.check(f'[wrapped](\n<{target}>)\n')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stderr.strip(),
                                 f'README.md: missing target {target}')

        # Actual block starts still interrupt the paragraph.
        for tag in ('<PRE>', '<script>', '<style>', '<textarea>',
                    '<div/>', '</div>', '<![CDATA[>'):
            with self.subTest(tag=tag):
                result = self.check(f'[example](\n{tag})\n')
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_angle_destinations_check_paths_with_spaces_and_literal_parentheses(self):
        path = 'guides/setup guide (v2.md'
        existing = {path: '# Install'}
        result = self.check(f'[manual](<{path}#install> "Guide")', existing)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.check(f'[manual](<{path}#missing>) [next](<next guide.md>)', existing)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            f'README.md: missing anchor {path}#missing',
            'README.md: missing target next guide.md',
        })

    def test_angle_delimiters_are_not_part_of_local_or_external_targets(self):
        url = 'https://example.org/manual_(2'
        result = self.check(f'[index](<guides/index.md>) [manual](<{url}>)', {
            'guides/index.md': '# Index', 'README_zh.md': f'[手册](<{url}>)',
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.check(f'[manual](<{url}>)')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), f'README language mismatch: {url}')

    def test_balanced_destinations_keep_full_local_path_and_fragment(self):
        page = 'guides/notes_(draft_(v2)).md'
        result = self.check(f'[read]({page}#summary "Guide")', {page: '# Summary'})
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.check(f'[read]({page}#absent)', {page: '# Summary'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'missing anchor {page}#absent', result.stderr)

    def test_bilingual_parity_does_not_collapse_distinct_url_suffixes(self):
        prefix = 'https://example.org/guide_(cli)'
        result = self.check(f'[guide]({prefix}/start)', {
            'README_zh.md': f'[指南]({prefix}/other)',
        })
        self.assertNotEqual(result.returncode, 0)
        for suffix in ('/start', '/other'):
            self.assertIn(f'README language mismatch: {prefix}{suffix}', result.stderr)

    def test_escaped_parentheses_in_a_linked_image_and_its_outer_target(self):
        result = self.check(r'[![badge](badge_\(new\).svg)](manual_(cli).md)')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing target badge_(new).svg',
            'README.md: missing target manual_(cli).md',
        })

    def test_bare_destinations_use_ascii_delimiters(self):
        for sep in ('\u00a0', '\u3000'):
            name = f'guide{sep}notes.md'
            with self.subTest(name=name):
                link = f'[guide]({name})'
                ok = self.check(link, {name: '# Guide'})
                self.assertEqual(ok.returncode, 0, ok.stderr)
                missing = self.check(link)
                self.assertNotEqual(missing.returncode, 0)
                self.assertEqual(missing.stderr.strip(), f'README.md: missing target {name}')
        for sep in (' ', '\t', '\x01', '\x7f'):
            with self.subTest(sep=sep):
                result = self.check(f'[plain text](not{sep}a-link.md)')
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_bare_destinations_decode_markdown_punctuation(self):
        # CommonMark backslash escapes apply to ASCII punctuation in bare
        # destinations, not just parentheses or backslashes.
        for target, escaped in (
            ('guides/setup_v2.md', r'guides/setup\_v2.md'),
            ('guides/guide-v2.md', r'guides/guide\-v2.md'),
            ('guides/install!.md', r'guides/install\!.md'),
            ('guides/manual.md', r'guides/manual\.md'),
        ):
            with self.subTest(escaped=escaped):
                result = self.check(f'[manual]({escaped}#install)', {target: '# Install'})
                self.assertEqual(result.returncode, 0, result.stderr)
                missing = self.check(f'[manual]({escaped}#absent)', {target: '# Install'})
                self.assertIn(f'missing anchor {target}#absent', missing.stderr)
        url = 'https://example.org/guide_v2?lang=zh&mode=read'
        escaped = r'https://example.org/guide\_v2?lang=zh\&mode=read'
        result = self.check(f'[Guide]({escaped})', {'README_zh.md': f'[手册]({url})'})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_entities_resolve_before_local_paths_and_fragments_are_checked(self):
        files = {'guides/setup notes.md': '# Install', 'raw&copy;.md': '# Literal'}
        text = ('[setup](<guides/setup&#32;notes&#46;md&#35;install>) '
                r'[literal](raw\&copy;.md)')
        good = self.check(text, files)
        self.assertEqual(good.returncode, 0, good.stderr)

    def test_encoded_dot_cannot_validate_an_unrelated_local_file(self):
        # The encoded dot used to be misread as a fragment on "missing&".
        # That unrelated file must not make the link appear to pass.
        bad = self.check('[bad](missing&#x2e;md) [bad anchor](<guides/setup&#32;notes.md#absent>)',
                         {'guides/setup notes.md': '# Install', 'missing&': 'unrelated'})
        self.assertNotEqual(bad.returncode, 0)
        self.assertEqual(set(bad.stderr.splitlines()), {
            'README.md: missing target missing.md',
            'README.md: missing anchor guides/setup notes.md#absent',
        })

    def test_parity_compares_rendered_external_destinations(self):
        english = '[guide](https://example.org/?lang=en&amp;page=2)'
        chinese = '[指南](<https://example.org/?lang=en&page=2>)'
        same = self.check(english, {'README_zh.md': chinese})
        self.assertEqual(same.returncode, 0, same.stderr)
        different = self.check(english, {'README_zh.md': chinese.replace('page=2', 'page=3')})
        self.assertNotEqual(different.returncode, 0)
        self.assertEqual(set(different.stderr.splitlines()), {
            'README language mismatch: https://example.org/?lang=en&page=2',
            'README language mismatch: https://example.org/?lang=en&page=3',
        })

    def test_wrapped_link_endings_check_local_and_external_targets(self):
        result = self.check('[Local](missing.md\n)\n'
                            '[Remote](<https://example.org/guide>\n  "Short title"\n)\n'
                            '[Working](valid.md\n  (title))', {'valid.md': '# Guide'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing target missing.md',
            'README language mismatch: https://example.org/guide',
        })

    def test_link_endings_cannot_cross_a_blank_line_or_removed_block(self):
        for gap in ('\n\n', '\n \t\n', '\n~~~\nexample\n~~~\n', '\n<!-- retired -->\n'):
            with self.subTest(gap=gap):
                result = self.check(f'[Not a link](absent.md{gap}"title")')
                self.assertEqual(result.returncode, 0, result.stderr)


    def test_multiline_title_content_still_checks_targets(self):
        for title in ('"long\n title"', "'long\n title'", '(long\n title)',
                      '"long\\\n title"', '"long\n+\n title"', '"long\n1.\n title"',
                      '"long\n    # literal"', '"long\n2. ordinary text"'):
            with self.subTest(title=title):
                result = self.check(f'[guide](missing.md {title})')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stderr.strip(), 'README.md: missing target missing.md')
        result = self.check('[guide](<notes.md#absent> "long\n title") '
                            '[web](https://example.org/guide "long\n title") '
                            '[after](another.md)', {'notes.md': '# Start'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(set(result.stderr.splitlines()), {
            'README.md: missing anchor notes.md#absent',
            'README language mismatch: https://example.org/guide',
            'README.md: missing target another.md',
        })

    def test_multiline_titles_cannot_continue_across_block_boundaries(self):
        for gap in ('\n\n', '\n \t\n', '\n> quote\n', '\n# heading\n',
                    '\n- list\n', '\n1. list\n', '\n<div>\n', '\n---\n',
                    '\n* * *\n', '\n___\n', '\n===\n', '\n~~~\n'):
            with self.subTest(gap=gap):
                result = self.check(f'[Not a link](absent.md "before{gap}after")')
                self.assertEqual(result.returncode, 0, result.stderr)
