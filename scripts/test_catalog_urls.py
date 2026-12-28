"""Check generated hrefs against standard Markdown URL destinations."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from shutil import copyfile


class CatalogURLTests(unittest.TestCase):
    def build(self, links, translations, *, invalid_url=None):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "scripts").mkdir()
            (root / "catalog").mkdir()
            script = root / "scripts/build_site.py"
            for name in (script.name, "markdown_destination.py"):
                copyfile(Path(__file__).with_name(name), script.with_name(name))
            (root / "README_zh.md").write_text(translations, encoding="utf-8")
            (root / "llms.txt").write_text("", encoding="utf-8")
            (root / "catalog/FULL.md").write_text(
                '<a id="official"></a>\n\n'
                "## Official\n\n"
                "| 项目或资源 | 说明 | 链接 |\n"
                "| --- | --- | --- |\n"
                f"| Handbook | An offline fixture. | {links} |\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, "-X", "utf8", str(script)],
                cwd=root, capture_output=True, text=True, encoding="utf-8", check=False,
            )
            if invalid_url is not None:
                self.assertNotEqual(result.returncode, 0, "invalid link was accepted")
                self.assertIn(f"Invalid resource URL: {invalid_url}", result.stderr)
                self.assertFalse((root / "docs/index.html").exists())
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            return {
                name: (root / "docs" / name).read_text(encoding="utf-8")
                for name in ("index.html", "categories/official.html")
            }

    def test_commented_links_do_not_become_catalog_destinations(self):
        active = 'https://example.org/active'
        skipped = 'https://example.org/retired'
        hidden = f'<!-- previous [Guide]({skipped}) -->'
        link = f'[Guide]({active})'
        for links in (f'{hidden} {link}', f'{link} {hidden}'):
            with self.subTest(links=links):
                for name, page in self.build(links, '').items():
                    self.assertIn(f'<h3><a href="{active}">Handbook</a>', page, name)
                    self.assertNotIn(skipped, page, name)

    def test_literal_comment_markers_do_not_hide_real_links(self):
        active = 'https://example.org/active'
        link = f'[Guide]({active})'
        for links in (f'`<!--` {link} `-->`', rf'\<!-- {link} -->',
                      f'<!-- unclosed {link}', f'{link} <!-- note -->'):
            with self.subTest(links=links):
                for page in self.build(links, '').values():
                    self.assertIn(f'<h3><a href="{active}">Handbook</a>', page)

    def test_invalid_authority_is_not_published_in_either_link_position(self):
        for url in ("https://example.org:docs/guide", "https://example.org:65536/guide",
                    "https://:8443/guide"):
            good = "[Project](https://example.org/project)"
            bad = f"[Guide]({url})"
            for links in (f"{bad} · {good}", f"{good} · {bad}"):
                with self.subTest(url=url, links=links):
                    self.build(links, "", invalid_url=url)

    def test_host_spaces_are_rejected_without_rejecting_spaces_in_paths(self):
        project = '[Project](https://example.org/project)'
        for target, decoded in (
                ('<https://ex ample.org/guide>', 'https://ex ample.org/guide'),
                ('https://ex&#32;ample.org/guide', 'https://ex ample.org/guide'),
                ('https://ex%20ample.org/guide', 'https://ex%20ample.org/guide')):
            bad = f'[Guide]({target})'
            for links in (f'{bad} · {project}', f'{project} · {bad}'):
                with self.subTest(links=links):
                    self.build(links, '', invalid_url=decoded)
        for segment in ('a b', 'a%20b'):
            url = f'https://example.org/{segment}'
            for page in self.build(f'[Guide](<{url}>)', '').values():
                self.assertIn(f'<h3><a href="{url}">Handbook</a>', page)

    def test_wrapped_chinese_description_stays_with_its_resource(self):
        project = "https://example.org/project"
        paragraph = (f"- [Project]({project}) - 工单建议只用于演示，\n"
                     "  不会执行操作。\n  Requires manual review.\n")
        for boundary in ("\n", "  - Nested note\n", "  1. Nested step\n", "  > Quote\n",
                         "  ## Heading\n", "  ---\n", "  ~~~\n  fenced\n  ~~~\n",
                         "  <!-- hidden -->\n", "- [Other](https://example.net) - 其他条目\n"):
            with self.subTest(boundary=boundary):
                readme = paragraph + boundary + "  Separate note.\n"
                pages = self.build(f"[Project]({project})", readme)
                for page, content in pages.items():
                    self.assertIn('<p class="resource-zh" lang="zh-CN">'
                                  '工单建议只用于演示， 不会执行操作。 Requires manual review.</p>', content, page)
                    self.assertNotIn("Separate note.", content, page)

    def test_valid_custom_ports_remain_in_published_links(self):
        primary = "https://example.org:8443/project"
        manual = "http://[2001:db8::1]:8080/guide"
        pages = self.build(f"[Project]({primary}) · [Guide]({manual})", "")
        for page, content in pages.items():
            self.assertIn(f'<h3><a href="{primary}">Handbook</a>', content, page)
            self.assertIn(f'<a aria-label="Guide：Handbook" href="{manual}">Guide</a>', content, page)

    def test_linked_badge_uses_project_target_and_badge_alt_text(self):
        project = "https://example.org/project"
        badge = "https://example.org/status.svg"
        manual = "https://example.org/manual"
        for alt, expected in (("Build status", "Build status"), ("", project)):
            with self.subTest(alt=alt):
                pages = self.build(
                    f'[![{alt}](<{badge}> "Build image")]({project} "Visit project") · [Manual]({manual})',
                    f"- [Project]({project}) - 项目说明\n",
                )
                for page, content in pages.items():
                    self.assertIn(f'<h3><a href="{project}">Handbook</a>', content, page)
                    self.assertIn(f'<a aria-label="{expected}：Handbook" href="{project}">{expected}</a>', content, page)
                    self.assertIn(f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>', content, page)
                    self.assertIn('<p class="resource-zh" lang="zh-CN">项目说明</p>', content, page)
                    self.assertNotIn(badge, content, page)

    def test_standalone_images_do_not_replace_or_add_navigation_links(self):
        project = "https://example.org/project"
        logo = "https://example.org/logo.png"
        pages = self.build(
            f'![Logo]({logo}) · [Guide ![icon]({logo})]({project}) · ![Logo]({logo})', "",
        )
        for page, content in pages.items():
            self.assertIn(f'<h3><a href="{project}">Handbook</a>', content, page)
            self.assertIn(f'<a aria-label="Guide icon：Handbook" href="{project}">Guide icon</a>', content, page)
            self.assertNotIn(logo, content, page)

    def test_escaped_image_marker_leaves_an_ordinary_link(self):
        project = "https://example.org/project"
        pages = self.build(rf"\![Guide]({project})", "")
        for page, content in pages.items():
            self.assertIn(f'<a aria-label="Guide：Handbook" href="{project}">Guide</a>', content, page)

    def test_link_examples_in_code_spans_never_supply_card_targets(self):
        primary = "https://example.org/real-project"
        manual = "https://example.org/manual"
        sample = "https://example.org/sample-only"
        for example in (f"`[Sample]({sample})`", f"``one ` [Sample]({sample})``"):
            with self.subTest(example=example):
                pages = self.build(
                    f"{example} · [Project]({primary}) · {example} · [Manual]({manual})",
                    f"- [Project]({primary}) - 实际项目说明\n",
                )
                for name, content in pages.items():
                    self.assertIn(f'<h3><a href="{primary}">Handbook</a>', content, name)
                    self.assertIn('<p class="resource-zh" lang="zh-CN">实际项目说明</p>', content, name)
                    self.assertIn(f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>', content, name)
                    self.assertNotIn(sample, content, name)

    def test_unmatched_and_escaped_backticks_leave_real_links_visible(self):
        primary = "https://example.org/real-project"
        manual = "https://example.org/manual"
        for prefix, suffix in (("` unmatched", ""), (r"\` literal", r"\`")):
            with self.subTest(prefix=prefix):
                pages = self.build(f"{prefix} [Project]({primary}) {suffix} · [Manual]({manual})", "")
                for name, content in pages.items():
                    self.assertIn(f'<h3><a href="{primary}">Handbook</a>', content, name)
                    self.assertIn(f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>', content, name)

    def test_secondary_reference_does_not_supply_the_resource_description(self):
        guide = "https://example.org/handbook"
        upstream = "https://example.org/upstream"
        pages = self.build(
            f"[Project]({guide}) · [Upstream documentation]({upstream})",
            f"- [Upstream]({upstream}) - 上游项目专属说明\n",
        )
        for name, content in pages.items():
            with self.subTest(page=name):
                self.assertFalse("上游项目专属说明" in content, name)
                self.assertIn(f'<a aria-label="Upstream documentation：Handbook" href="{upstream}">Upstream documentation</a>', content)

    def test_translation_keeps_path_query_and_fragment_trailing_slashes(self):
        for prefix in ("https://example.org/guide", "https://example.org/?next=guide",
                       "https://example.org/#guide"):
            for primary, other in ((prefix, prefix + "/"), (prefix + "/", prefix)):
                with self.subTest(primary=primary):
                    pages = self.build(
                        f"[Guide]({primary})",
                        f"- [Exact]({primary}) - 准确说明\n- [Different]({other}) - 其他资源说明\n",
                    )
                    for name, content in pages.items():
                        self.assertIn('<p class="resource-zh" lang="zh-CN">准确说明</p>', content, name)
                        self.assertNotIn("其他资源说明", content, name)

    def test_chinese_descriptions_accept_http_and_scheme_case_variants(self):
        for catalog_url, readme_url in (
            ("http://example.org/docs", "http://example.org/docs"),
            ("https://example.org/Guide", "HTTPS://example.org/Guide"),
            ("HtTp://example.org?lang=zh", "http://example.org/?lang=zh"),
        ):
            with self.subTest(catalog_url=catalog_url, readme_url=readme_url):
                pages = self.build(f"[Guide]({catalog_url})",
                                   f"- [项目]({readme_url}) - 准确说明\n")
                for name, content in pages.items():
                    self.assertIn(f'<h3><a href="{catalog_url}">Handbook</a>', content, name)
                    self.assertIn('<p class="resource-zh" lang="zh-CN">准确说明</p>', content, name)

    def test_dns_host_case_does_not_hide_a_translation(self):
        for primary, translated in (
            ("https://DoCs.Example.Org/Guide?lang=ZH#Start",
             "https://docs.example.org/Guide?lang=ZH#Start"),
            ("http://example.org:8080/Guide", "http://EXAMPLE.ORG:8080/Guide"),
        ):
            with self.subTest(primary=primary):
                pages = self.build(
                    f"[Guide]({primary})",
                    f"- [Guide]({translated}) - 中文指南\n",
                )
                for page, content in pages.items():
                    self.assertTrue('<p class="resource-zh" lang="zh-CN">中文指南</p>' in content, page)
                    self.assertTrue(f'<h3><a href="{primary}">Handbook</a>' in content, page)

    def test_ipv6_zone_ids_remain_case_sensitive(self):
        primary = "http://[fe80::1%25Eth0]/guide"
        pages = self.build(f"[Guide]({primary})",
                           "- [Other](http://[fe80::1%25eth0]/guide) - 其他资料\n")
        for page, content in pages.items():
            self.assertNotIn('class="resource-zh"', content, page)

    def test_host_matching_keeps_port_query_and_fragment_distinctions(self):
        primary = "https://EXAMPLE.ORG:8080/Guide?q=Ab#Top"
        others = ("https://example.org:8081/Guide?q=Ab#Top",
                  "https://example.org:8080/Guide?q=ab#Top",
                  "https://example.org:8080/Guide?q=Ab#top")
        pages = self.build(f"[Guide]({primary})",
                           "".join(f"- [Other]({url}) - 其他资料\n" for url in others))
        for page, content in pages.items():
            self.assertNotIn('class="resource-zh"', content, page)

    def test_chinese_descriptions_keep_protocol_and_path_case_distinct(self):
        pages = self.build("[Guide](http://example.org/Guide)",
                           "- [TLS](https://example.org/Guide) - 协议不同\n"
                           "- [Lowercase](http://example.org/guide) - 路径不同\n")
        for name, content in pages.items():
            self.assertNotIn('class="resource-zh"', content, name)

    def test_bare_origin_and_root_path_still_share_a_translation(self):
        origin = "https://example.org"
        for suffix in ("", "?lang=zh", "#start"):
            with self.subTest(suffix=suffix):
                pages = self.build(
                    f"[Guide]({origin}{suffix})",
                    f"- [Root]({origin}/{suffix}) - 根目录说明\n",
                )
                for name, content in pages.items():
                    self.assertIn('<p class="resource-zh" lang="zh-CN">根目录说明</p>', content, name)

    def test_padded_primary_link_keeps_its_target_and_translation(self):
        primary = "https://example.org/project_(v2)"
        manual = "https://example.org/manual"
        for destination in (primary, f"<{primary}>"):
            with self.subTest(destination=destination):
                pages = self.build(
                    f'[Project](  {destination} "Project" ) · [Manual]({manual})',
                    f"- [说明](\t<{primary}> ) - 项目说明\n",
                )
                for name, content in pages.items():
                    self.assertTrue(f'<h3><a href="{primary}">Handbook</a>' in content, name)
                    self.assertTrue(f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>' in content, name)
                    self.assertTrue('<p class="resource-zh" lang="zh-CN">项目说明</p>' in content, name)

    def test_balanced_parentheses_and_url_suffix_survive(self):
        guide = "https://example.org/Topic_(ML_(research))?mode=notes&view=code#results"
        manual = "https://example.org/manual_(cli)#usage"
        pages = self.build(
            f"[Guide]({guide}) · [Manual]({manual})",
            f"- [Handbook]({guide}) - 研究笔记\n",
        )
        guide_href = guide.replace("&", "&amp;")
        for name, content in pages.items():
            with self.subTest(page=name):
                needle = f'<a href="{guide_href}">Handbook</a>'
                self.assertTrue(needle in content, f'{name} missing {needle}')
                needle = f'<a aria-label="Guide：Handbook" href="{guide_href}">Guide</a>'
                self.assertTrue(needle in content, f'{name} missing {needle}')
                needle = f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>'
                self.assertTrue(needle in content, f'{name} missing {needle}')
                needle = '<p class="resource-zh" lang="zh-CN">研究笔记</p>'
                self.assertTrue(needle in content, f'{name} missing {needle}')

    def test_titled_primary_link_keeps_card_target_and_translation(self):
        guide = "https://example.org/guide_(cli)"
        manual = "https://example.org/manual"
        # A Markdown link inside a title is display text, not a third destination.
        noise = "https://example.org/not-a-resource"
        for title in (f'"Open [notes]({noise})"', "'Read it'", r'(Guide \) notes)'):
            with self.subTest(title=title):
                pages = self.build(
                    f"[Project]({guide} {title}) · [Manual]({manual})",
                    f'- [Handbook]({guide} "中文标题") - 使用说明\n',
                )
                for name, content in pages.items():
                    with self.subTest(page=name):
                        self.assertTrue(f'<h3><a href="{guide}">Handbook</a>' in content, name)
                        self.assertTrue(f'<a aria-label="Project：Handbook" href="{guide}">Project</a>' in content, name)
                        self.assertTrue(f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>' in content, name)
                        self.assertTrue('<p class="resource-zh" lang="zh-CN">使用说明</p>' in content, name)
                        self.assertFalse(noise in content, name)

    def test_angle_destinations_keep_primary_target_translation_and_secondary_link(self):
        guide = "https://example.org/guide(v2?lang=zh&view=full"
        manual = "https://example.org/manual)"
        noise = "https://example.org/not-a-resource"
        pages = self.build(
            f'[Guide](<{guide}> "Read [notes]({noise})") · [Manual](<{manual}>)',
            f"- [Handbook](<{guide}> '中文标题') - 尖括号链接说明\n",
        )
        for name, content in pages.items():
            with self.subTest(page=name):
                href = guide.replace("&", "&amp;")
                self.assertIn(f'<h3><a href="{href}">Handbook</a>', content)
                self.assertIn(f'<a aria-label="Guide：Handbook" href="{href}">Guide</a>', content)
                self.assertIn(f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>', content)
                self.assertIn('<p class="resource-zh" lang="zh-CN">尖括号链接说明</p>', content)
                self.assertNotIn(noise, content)

    def test_angle_primary_is_not_silently_replaced_by_a_bare_secondary(self):
        guide = "https://example.org/guide(v2"
        manual = "https://example.org/manual"
        pages = self.build(f"[Guide](<{guide}>) · [Manual]({manual})", "")
        for name, content in pages.items():
            with self.subTest(page=name):
                self.assertIn(f'<h3><a href="{guide}">Handbook</a>', content)
                self.assertIn(f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>', content)

    def test_entity_spelling_does_not_change_navigation_or_translation(self):
        raw = 'https://example.org/résumé?q=Jev&lang=zh'
        bare = 'https://example.org/r&eacute;sum&#233;?q=Jev&amp;lang=zh'
        angle = '<https://example.org/r&#xE9;sumé?q=Jev&#x26;lang=zh>'
        for primary, translated in ((bare, raw), (angle, raw), (raw, bare)):
            with self.subTest(primary=primary):
                pages = self.build(f'[Project]({primary}) · [Other]({angle})',
                                   f'- [Project]({translated}) - 项目说明\n')
                for page, content in pages.items():
                    href = raw.replace('&', '&amp;')
                    self.assertIn(f'<h3><a href="{href}">Handbook</a>', content, page)
                    for label in ('Project', 'Other'):
                        self.assertIn(f'<a aria-label="{label}：Handbook" href="{href}">{label}</a>',
                                      content, page)
                    self.assertTrue('<p class="resource-zh" lang="zh-CN">项目说明</p>' in content, page)

    def test_literal_ampersands_and_entity_like_text_are_preserved(self):
        # Markdown requires a semicolon and a known name; escaped ampersands
        # and newly decoded characters must not be expanded a second time.
        for suffix, literal in ((r'\&amp;', '&amp;'), ('&amp;amp;', '&amp;'),
                                ('&copy', '&copy'), ('&notARealName;', '&notARealName;'),
                                ('&#12345678;', '&#12345678;'), ('%26amp%3B', '%26amp%3B')):
            with self.subTest(suffix=suffix):
                base = 'https://example.org/?q='
                pages = self.build(f'[Project]({base}{suffix})', '')
                href = (base + literal).replace('&', '&amp;')
                for page, content in pages.items():
                    self.assertTrue(f'<h3><a href="{href}">Handbook</a>' in content, page)

    def test_plain_and_percent_encoded_urls_are_not_rewritten(self):
        guide = "https://example.org/notes"
        manual = "https://example.org/topic_%28research%29#intro"
        pages = self.build(
            f"[Guide]({guide}) · [Manual]({manual})",
            f"- [Handbook]({guide}) - 文档\n",
        )
        for name, content in pages.items():
            with self.subTest(page=name):
                needle = f'<a href="{guide}">Handbook</a>'
                self.assertTrue(needle in content, f'{name} missing {needle}')
                needle = f'<a aria-label="Manual：Handbook" href="{manual}">Manual</a>'
                self.assertTrue(needle in content, f'{name} missing {needle}')
                needle = '<p class="resource-zh" lang="zh-CN">文档</p>'
                self.assertTrue(needle in content, f'{name} missing {needle}')


    def test_bare_escaped_punctuation_matches_rendered_destination(self):
        for escaped, url in (
            (r'https://example.org/guide\_v2', 'https://example.org/guide_v2'),
            (r'https://example.org/guide\-v2', 'https://example.org/guide-v2'),
            (r'https://example.org/guide\!v2', 'https://example.org/guide!v2'),
            (r'https://example.org/guide?lang=zh\&mode=read', 'https://example.org/guide?lang=zh&mode=read'),
        ):
            with self.subTest(escaped=escaped):
                pages = self.build(
                    f"[Guide]({escaped})",
                    f"- [Handbook]({url}) - 准确说明\n",
                )
                href = url.replace('&', '&amp;')
                for page, content in pages.items():
                    self.assertIn(f'<a aria-label="Guide：Handbook" href="{href}">Guide</a>', content, page)
                    self.assertIn('<p class="resource-zh" lang="zh-CN">准确说明</p>', content, page)


if __name__ == "__main__":
    unittest.main()
