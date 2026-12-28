"""The offline checker reads each referenced document for fragments once."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class AnchorCacheTests(unittest.TestCase):
    def run_fixture(self, bad=False):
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
            target = root / "GUIDE.md"
            target.write_text("## Setup\n## Setup\n<a id=\"manual\"></a>\n", encoding="utf-8")
            links = ["[jump](GUIDE.md#setup)", "[jump](./GUIDE.md#setup-1)", "[jump](GUIDE.md#manual)"] * 100
            if bad:
                links.append("[absent](GUIDE.md#setup-2)")
            (root / "README.md").write_text("\n".join(links), encoding="utf-8")
            (root / "README_zh.md").write_text("[jump](GUIDE.md#setup)\n", encoding="utf-8")
            wrapper = """
import runpy, sys
from pathlib import Path
original = Path.read_text
reads = 0
def count(self, *args, **kwargs):
    global reads
    if self.resolve() == Path(sys.argv[2]).resolve():
        reads += 1
    return original(self, *args, **kwargs)
Path.read_text = count
sys.path.insert(0, str(Path(sys.argv[1]).parent))
try:
    runpy.run_path(sys.argv[1], run_name='__main__')
finally:
    print(f'guide reads={reads}')
"""
            return subprocess.run([sys.executable, "-c", wrapper, str(script), str(target)],
                                  capture_output=True, text=True, encoding="utf-8")

    def test_fragment_lookups_reuse_one_anchor_scan(self):
        result = self.run_fixture()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Passed: local Markdown links", result.stdout)
        print(result.stdout.strip())
        # One ordinary outgoing-link scan, one cached anchor scan.
        self.assertIn("guide reads=2\n", result.stdout)

    def test_missing_anchor_is_still_reported(self):
        result = self.run_fixture(bad=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), "README.md: missing anchor GUIDE.md#setup-2")
