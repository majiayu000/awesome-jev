"""Exercise both historical resource lists through the offline checker."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class RepositoryResourceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.script = root / 'scripts/check_repository.py'
        self.script.parent.mkdir()
        for name in (self.script.name, "markdown_destination.py"):
            shutil.copyfile(Path(__file__).with_name(name), self.script.with_name(name))
        for name in ('README.md', 'README_zh.md'):
            (root / name).touch()
        self.files = [root / name for name in ('catalog/entries.json', 'docs/data/entries.json')]
        self.valid = [{'name': '示例', key: 'https://example.org', 'stars': None}
                      for key in ('repo_url', 'site_url', 'post_url')]
        for path in self.files:
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(self.valid), encoding='utf-8')

    def check(self):
        return subprocess.run([sys.executable, str(self.script)], capture_output=True, text=True)

    def test_each_source_field_can_supply_the_only_link(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_at_least_one_source_is_an_absolute_web_url(self):
        for path in self.files:
            for candidate in ('pending', 'owner/repo', '//example.org/item', 'https://',
                              'ftp://example.org/file', 'https://[broken', 'https://exa mple.org',
                              'https://example.org:bad', 'https://example.org:65536'):
                with self.subTest(file=path.parent.name, candidate=candidate):
                    path.write_text(json.dumps([{'name': 'Item', 'site_url': candidate}]), encoding='utf-8')
                    result = self.check()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f'{path.relative_to(self.script.parent.parent)}: entry 1', result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
            path.write_text(json.dumps([{'name': 'Item', 'repo_url': 'pending',
                                         'post_url': 'HTTP://example.org:8080/article?id=1#demo'}]),
                            encoding='utf-8')
            result = self.check()
            self.assertEqual(result.returncode, 0, result.stderr)
            path.write_text(json.dumps(self.valid), encoding='utf-8')

    def test_percent_decoded_domain_must_be_usable(self):
        bad = ('example.org%2Fdocs', 'exa%23mple.org', 'exa%3Fmple.org',
               'exa%40mple.org', 'exa%3Ample.org', 'exa%5Cmple.org',
               'exa%20mple.org', 'exa%00mple.org', 'exa%7Fmple.org', 'exa%ZZmple.org')
        good = ('https://ex%61mple.org/guide', 'https://[::1]:8080/',
                'https://example.org/a%2Fb?q=%23#x%3Fy')
        for path in self.files:
            rows = [{'name': 'Item', 'site_url': 'https://' + host} for host in bad]
            rows.extend({'name': 'Item', 'site_url': url} for url in good)
            rows.append({'name': 'Item', 'repo_url': 'https://' + bad[0], 'post_url': good[0]})
            path.write_text(json.dumps(rows), encoding='utf-8')
            result = self.check()
            relative = path.relative_to(self.script.parent.parent)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stderr.splitlines(), [
                f'{relative}: entry {i} needs an absolute HTTP(S) resource link'
                for i in range(1, len(bad) + 1)
            ])
            path.write_text(json.dumps(self.valid), encoding='utf-8')

    def test_resource_lists_reject_non_json_numeric_tokens(self):
        template = '[{"name":"Sample","site_url":"https://example.org","meta":{"score":%s}}]'
        for path in self.files:
            for token in ('NaN', 'Infinity', '-Infinity'):
                with self.subTest(path=path, token=token):
                    path.write_text(template % token, encoding='utf-8')
                    result = self.check()
                    self.assertNotEqual(result.returncode, 0)
                    relative = path.relative_to(self.script.parent.parent)
                    self.assertIn(f'{relative}: invalid JSON number: {token}', result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
            for token in ('null', '0', '-2.5e3', '"NaN"', '"Infinity"', '"-Infinity"'):
                with self.subTest(path=path, token=token):
                    path.write_text(template % token, encoding='utf-8')
                    result = self.check()
                    self.assertEqual(result.returncode, 0, result.stderr)
            path.write_text(json.dumps(self.valid), encoding='utf-8')

    def test_duplicate_members_are_rejected_in_each_resource_list(self):
        for path in self.files:
            for members, duplicate in (
                ('"name":"First","name":"Second","site_url":"https://example.org"', 'name'),
                (r'"name":"Item","site_url":"https://example.org","site\u005furl":"https://example.net"',
                 'site_url'),
                ('"name":"Item","site_url":"https://example.org","meta":{"id":1,"id":2}', 'id'),
            ):
                with self.subTest(path=path, duplicate=duplicate):
                    path.write_text('[{' + members + '}]', encoding='utf-8')
                    result = self.check()
                    self.assertNotEqual(result.returncode, 0)
                    relative = path.relative_to(self.script.parent.parent)
                    self.assertIn(f'{relative}: duplicate JSON member: {duplicate!r}', result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
            # The same names in different objects are independent.
            path.write_text('[{"name":"A","site_url":"https://example.org","meta":{"name":"B"}},'
                            '{"name":"C","site_url":"https://example.net"}]', encoding='utf-8')
            result = self.check()
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_resource_after_good_records_is_reported(self):
        for path in self.files:
            for record in (None, {'name': '   ', 'site_url': 'https://example.org'},
                           {'name': 'Item', 'repo_url': None, 'site_url': ' ', 'post_url': 42}):
                with self.subTest(file=path.parent.name, record=record):
                    path.write_text(json.dumps([*self.valid, record]), encoding='utf-8')
                    result = self.check()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(f'{path.relative_to(self.script.parent.parent)}: entry 4', result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
            path.write_text(json.dumps(self.valid), encoding='utf-8')
