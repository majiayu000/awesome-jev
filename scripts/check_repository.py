"""Offline checks for the maintained Markdown list; run with Python 3."""
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
# A linked badge has two destinations: the surrounding link and the image.
# Look ahead without consuming either, so the image is checked on its own too.
# A same-line title is display text; validate the destination alone.
LINK_TITLE = r"""(?:[ \t]+(?:"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\((?:\\.|[^()\\\n])*\)))?[ \t]*"""
LINK = re.compile(rf"(?=\[(?:[^\[\]\n]|!\[[^\]\n]*\]\([^\s)]+{LINK_TITLE}\))*\]\(([^\s)]+){LINK_TITLE}\))")
errors = []


def markdown_prose(path):
    """Ignore top-level fenced examples in both link and anchor checks."""
    fence = None
    prose = []
    for line in path.read_text(encoding="utf-8-sig").split("\n"):
        match = re.fullmatch(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip(" \t"):
                fence = None
        elif match and (match[1][0] == "~" or "`" not in match[2]):
            fence = match[1]
        else:
            prose.append(line)
    return "\n".join(prose)


def links(path):
    return LINK.findall(markdown_prose(path))


def anchors(path):
    text = markdown_prose(path)
    result = set(re.findall(r'\bid=["\']([^"\']+)["\']', text))
    for heading in re.findall(r"^ {0,3}#{1,6}[ \t]+(.+)$", text, re.MULTILINE):
        # Slugs use the visible heading, not closing hashes or link destinations.
        heading = re.sub(r"[ \t]+#+[ \t]*$", "", heading).strip(" \t")
        heading = re.sub(rf"\[([^\]]*)\]\((?:[^()\s]|\([^()\s]*\))*{LINK_TITLE}\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        candidate, suffix = slug, 0
        while candidate in result:
            suffix += 1
            candidate = f"{slug}-{suffix}"
        result.add(candidate)
    return result


# Historical research and generated website HTML are outside this Markdown check.
files = list(ROOT.glob("*.md"))
for folder in ("taxonomy", "patterns", "catalog", "updates", "guides", "examples"):
    files.extend((ROOT / folder).glob("*.md"))
published = ROOT / "docs"
files.extend(published.rglob("*.md"))
for path in files:
    for link in links(path):
        parsed = urlsplit(link)
        if parsed.scheme or parsed.netloc:
            continue
        target = (path.parent / unquote(parsed.path)).resolve() if parsed.path else path
        if path.is_relative_to(published) and not target.is_relative_to(published):
            errors.append(f"{path.relative_to(ROOT)}: outside published docs: {link}")
        elif not target.exists():
            errors.append(f"{path.relative_to(ROOT)}: missing target {link}")
        elif parsed.fragment and target.suffix == ".md":
            if unquote(parsed.fragment) not in anchors(target):
                errors.append(f"{path.relative_to(ROOT)}: missing anchor {link}")

english, chinese = [
    {url for url in links(ROOT / name) if url.startswith("https://")}
    for name in ("README.md", "README_zh.md")
]
for url in sorted(english ^ chinese):
    errors.append(f"README language mismatch: {url}")


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


for path in (ROOT / "catalog/entries.json", ROOT / "docs/data/entries.json"):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list) or not data:
            errors.append(f"{path.relative_to(ROOT)}: expected a nonempty resource list")
            continue
        for index, entry in enumerate(data, start=1):
            if not isinstance(entry, dict) or not has_text(entry.get("name")):
                errors.append(f"{path.relative_to(ROOT)}: entry {index} needs a resource name")
            elif not any(has_text(entry.get(key)) for key in ("repo_url", "site_url", "post_url")):
                errors.append(f"{path.relative_to(ROOT)}: entry {index} needs a resource link")
    except (ValueError, OSError) as error:
        errors.append(f"{path.relative_to(ROOT)}: {error}")

if errors:
    raise SystemExit("\n".join(errors))
print(f"Passed: local Markdown links in {len(files)} files, bilingual external links, catalog JSON.")
