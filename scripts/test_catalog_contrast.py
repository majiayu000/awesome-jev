"""Check normal-size text against the solid surfaces in the catalog palette."""
import re
import unittest
from pathlib import Path


CSS_PATH = (Path(__file__).resolve().parents[1] / "docs/css/style.css")
CSS = re.sub(r"/\*.*?\*/", "", CSS_PATH.read_text(encoding="utf-8"), flags=re.S)


def declarations(selector):
    """Collect declarations from rules with this selector (including media overrides)."""
    result = {}
    for group, body in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS):
        if selector in (item.strip() for item in group.split(",")):
            result.update(part.strip().split(":", 1) for part in body.split(";") if ":" in part)
    return result


def luminance(color):
    rgb = color.lstrip("#")
    channels = [int(rgb[i:i+2], 16) / 255 for i in (0, 2, 4)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))


class CatalogContrastTests(unittest.TestCase):
    def test_catalog_text_palette_on_its_actual_surfaces(self):
        tokens = {**declarations(":root"), **declarations(".catalog-section")}

        def color(selector, prop):
            value = declarations(selector)[prop]
            token = re.fullmatch(r"var\((--[\w-]+)\)", value)
            return tokens[token[1]] if token else value

        for text, surface in [
            (".search-help", ".catalog-section"),
            (".catalog-status", ".catalog-section"),
            (".catalog-actions>button", ".catalog-section"),
            ("#share-status", ".catalog-section"),
            (".category-directory [aria-current=page]", ".catalog-section"),
            (".catalog-footnote", ".catalog-section"),
            (".resource-domain", ".card"),
        ]:
            with self.subTest(text=text, surface=surface):
                light, dark = sorted([luminance(color(text, "color")),
                                      luminance(color(surface, "background"))], reverse=True)
                ratio = (light + 0.05) / (dark + 0.05)
                self.assertGreaterEqual(ratio, 4.5, f"{text} on {surface}: {ratio:.2f}:1")

    def test_learning_paragraph_links_have_a_noncolor_cue(self):
        link = declarations(".learning-copy>p a")
        self.assertIn("underline", link.get("text-decoration", "").split())

    def test_footer_keyboard_focus_outline_on_dark_background(self):
        footer = declarations(".site-footer")
        tokens = {**declarations(":root"), **footer}
        outline = declarations("a:focus-visible")["outline"].split()[-1]
        token = re.fullmatch(r"var\((--[\w-]+)\)", outline)
        focus = tokens[token[1]] if token else outline
        light, dark = sorted((luminance(focus), luminance(footer["background"])), reverse=True)
        self.assertGreaterEqual((light + 0.05) / (dark + 0.05), 3.0)
