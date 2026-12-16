"""Run the contributor check against a tiny, offline Markdown repository."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class RepositoryLinkTests(unittest.TestCase):
    def check(self, text):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / 'scripts/check_repository.py'
            script.parent.mkdir()
            shutil.copyfile(Path(__file__).with_name(script.name), script)
            for name in ('catalog/entries.json', 'docs/data/entries.json'):
                path = root / name
                path.parent.mkdir(parents=True)
                path.write_text('[{"name":"Sample","site_url":"https://example.org"}]', encoding='utf-8')
            (root / 'README.md').write_text(text, encoding='utf-8')
            (root / 'README_zh.md').write_text('', encoding='utf-8')
            return subprocess.run([sys.executable, str(script)], capture_output=True, text=True)

    def test_example_links_do_not_require_files_or_translations(self):
        for fence in ('````', '~~~'):
            with self.subTest(fence=fence):
                result = self.check(f'  {fence}md\n```\n[example](absent.md)\n'
                                    f'[sample](https://example.org)\n{fence}   \n')
                self.assertEqual(result.returncode, 0, result.stderr)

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
