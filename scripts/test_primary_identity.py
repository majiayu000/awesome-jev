"""A resource has one primary destination across the current catalog."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import build_site


class PrimaryIdentityTests(unittest.TestCase):
    def build(self, first, second, shared=None):
        link = "" if shared is None else f" · [Manual]({shared})"
        files = {
            "README_zh.md": "",
            "FULL.md": (
                '<a id="official"></a>\n## Official\n'
                f'| First | First entry. | [Project]({first}){link} |\n'
                '<a id="apps"></a>\n## Apps\n'
                f'| Second | Second entry. | [Project]({second}){link} |\n'
            ),
            "llms.txt": "",
        }
        with patch.object(Path, "read_text", lambda path, *, encoding: files[path.name]):
            return build_site.build()

    def test_equivalent_primary_destinations_fail_across_categories(self):
        for first, second in (
            ("HTTPS://EXAMPLE.ORG:8443/Docs?q=A#Top", "https://example.org:8443/Docs?q=A#Top"),
            ("http://example.org", "http://example.org/"),
            ("https://example.org?q=1", "https://example.org/?q=1"),
        ):
            with self.subTest(first=first, second=second):
                with self.assertRaises(ValueError) as error:
                    self.build(first, second)
                self.assertEqual(str(error.exception), f"Duplicate primary resource URL: {second}: "
                                 "First (official) and Second (apps)")

    def test_distinct_destinations_and_shared_secondary_keep_original_spelling(self):
        shared = "https://example.org/manual"
        for first, second in (
            ("HTTP://EXAMPLE.ORG/", "https://example.org/"),
            ("https://EXAMPLE.ORG:8443/Docs", "https://example.org:8444/Docs"),
            ("https://EXAMPLE.ORG/Docs", "https://example.org/docs"),
            ("https://example.org/x", "https://example.org/x/"),
            ("https://example.org/?q=A", "https://example.org/?q=a"),
            ("https://example.org/#Top", "https://example.org/#top"),
            ("http://[fe80::1%25ethA]/", "http://[fe80::1%25etha]/"),
        ):
            with self.subTest(first=first, second=second):
                outputs = self.build(first, second, shared)
                rows = json.loads(outputs["data/catalog.json"])["resources"]
                self.assertEqual([[item["url"] for item in row["links"]] for row in rows],
                                 [[first, shared], [second, shared]])
