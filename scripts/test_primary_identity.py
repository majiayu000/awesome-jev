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
            ("http://example.org:80", "http://example.org/"),
            ("https://EXAMPLE.ORG:00443/?q=A", "https://example.org/?q=A"),
            ("https://[fe80::1%25ethA]:443", "https://[fe80::1%25ethA]/"),
            ("https://example.org?q=1", "https://example.org/?q=1"),
        ):
            with self.subTest(first=first, second=second):
                with self.assertRaises(ValueError) as error:
                    self.build(first, second)
                self.assertEqual(str(error.exception), f"Duplicate primary resource URL: {second}: "
                                 "First (official) and Second (apps)")

    def test_unicode_and_browser_serialized_primary_are_one_destination(self):
        for literal, encoded in (
            ("https://example.org/文档", "https://example.org/%E6%96%87%E6%A1%A3"),
            ("https://example.org/?主题=猫", "https://example.org/?%E4%B8%BB%E9%A2%98=%E7%8C%AB"),
            ("https://example.org/#🧭", "https://example.org/#%F0%9F%A7%AD"),
            ("https://example.org/文档", "https://example.org/%e6%96%87%E6%a1%a3"),
            ("https://example.org/?q=%2F", "https://example.org/?q=%2f"),
            ("https://example.org/#%AB", "https://example.org/#%ab"),
        ):
            with self.subTest(literal=literal):
                with self.assertRaisesRegex(ValueError, "Duplicate primary resource URL"):
                    self.build(literal, encoded)

    def test_unicode_translation_keeps_submitted_resource_spelling(self):
        literal = "https://example.org/指南?q=猫#图"
        encoded = "https://example.org/%E6%8C%87%E5%8D%97?q=%E7%8C%AB#%E5%9B%BE"
        for submitted, translated in ((literal, encoded), (encoded, literal),
                                      (encoded.lower(), literal), (literal, encoded.lower())):
            files = {"README_zh.md": f"- [Guide]({translated}) - 中文指南\n",
                     "FULL.md": '<a id="official"></a>\n## Official\n'
                                f'| Guide | A guide. | [Docs]({submitted}) |\n',
                     "llms.txt": ""}
            with self.subTest(submitted=submitted), patch.object(
                    Path, "read_text", lambda path, *, encoding: files[path.name]):
                outputs = build_site.build()
                record, = json.loads(outputs["data/catalog.json"])["resources"]
                self.assertEqual(record["description_zh"], "中文指南")
                self.assertEqual(record["links"][0]["url"], submitted)
                for page in ("index.html", "categories/official.html"):
                    self.assertIn(f'href="{submitted}"', outputs[page])
                    self.assertIn('lang="zh-CN">中文指南</p>', outputs[page])

    def test_unicode_identity_keeps_reserved_escapes_and_distinct_unicode(self):
        for first, second in (("/a%2Fb/é", "/a/b/%C3%A9"),
                              ("/%25E7%258C%25AB", "/猫"),
                              ("/café", "/cafe\u0301"),
                              ("/?q=a%26b", "/?q=a&b")):
            with self.subTest(first=first, second=second):
                rows = self.build("https://example.org" + first, "https://example.org" + second)
                self.assertEqual(len(json.loads(rows["data/catalog.json"])["resources"]), 2)

    def test_dot_segments_match_navigation_without_rewriting_resource_urls(self):
        cases = (
            ("/tools/../docs", "/docs"), ("/tools/.", "/tools/"),
            ("/tools/%2E%2e/docs", "/docs"), ("/../..", "/"),
            (r"/tools\nested/../docs", "/tools/docs"),
            ("/one//two/../three", "/one//three"),
            ("/tools/../?q=../value#./x", "/?q=../value#./x"),
        )
        for raw, canonical in cases:
            first, second = ("https://example.org" + value for value in (raw, canonical))
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(ValueError, "Duplicate primary resource URL"):
                    self.build(first, second)
                readme = f"- [Guide]({second}) - 中文指南\n"
                files = {"README_zh.md": readme, "llms.txt": "",
                         "FULL.md": '<a id="official"></a>\n## Official\n'
                                    f'| Guide | Example. | [Docs]({first}) |\n'}
                with patch.object(Path, "read_text", lambda path, *, encoding: files[path.name]):
                    outputs = build_site.build()
                record, = json.loads(outputs["data/catalog.json"])["resources"]
                self.assertEqual(record["description_zh"], "中文指南")
                self.assertEqual(record["links"][0]["url"], first)
                self.assertIn(f'href="{first}"', outputs["categories/official.html"])

    def test_dot_segments_do_not_collapse_distinct_destinations(self):
        for first, second in (("/a//b", "/a/b"), ("/a%2Fb/../c", "/a/c"),
                              ("/a/%252e%252e/b", "/b"), ("/.../x", "/x"),
                              ("/?q=a/../b", "/?q=b"), ("/#a/../b", "/#b")):
            with self.subTest(first=first):
                outputs = self.build("https://example.org" + first, "https://example.org" + second)
                self.assertEqual(len(json.loads(outputs["data/catalog.json"])["resources"]), 2)

    def test_default_port_uses_same_translation_key(self):
        for scheme, host, port in (("http", "example.org", "80"),
                                   ("https", "example.org", "00443"),
                                   ("https", "[fe80::1%25ethA]", "443")):
            with self.subTest(host=host, port=port):
                bare = f"{scheme}://{host}/Docs?q=A#Top"
                explicit = f"{scheme}://{host}:{port}/Docs?q=A#Top"
                entries = build_site.chinese_descriptions(f"- [Guide]({explicit}) - 翻译\n")
                self.assertEqual(entries, {build_site.translation_key(bare): "翻译"})

    def test_default_port_suffix_does_not_rewrite_malformed_authority(self):
        for authority in ("example.org:8443:443", "example.org::443", "2001:db8::1:443",
                          "example.org:443x", "[bad]:443", "[::1]extra:443", ":443"):
            with self.subTest(authority=authority):
                url = f"https://{authority}/"
                self.assertEqual(build_site.translation_key(url), url)

    def test_distinct_destinations_and_shared_secondary_keep_original_spelling(self):
        shared = "https://example.org/manual"
        for first, second in (
            ("HTTP://EXAMPLE.ORG/", "https://example.org/"),
            ("https://example.org:80/", "https://example.org/"),
            ("http://example.org:443/", "http://example.org/"),
            ("https://[fe80::1%25ethA]:443/", "https://[fe80::1%25etha]/"),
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
