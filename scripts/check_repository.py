"""Offline checks for the maintained Markdown list; run with Python 3."""
import json
import re
from pathlib import Path
from string import punctuation
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
# A same-line title is display text; validate the destination alone.
LINK_END = re.compile(r"""(?:[ \t]+(?:"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|\((?:\\.|[^()\\\n])*\)))?[ \t]*\)""")
# Angle-delimited destinations allow spaces and unbalanced parentheses. An
# escaped angle bracket is content; an unescaped one ends or invalidates the target.
ANGLE_DESTINATION = re.compile(r"<((?:\\[^\r\n]|[^<>\\\r\n])*)>")
BACKTICKS_OR_EOL = re.compile(r"`+|\n")
errors = []


def destination(text, start):
    """Read an angle-delimited or balanced bare Markdown destination."""
    if text.startswith('<', start):
        target = ANGLE_DESTINATION.match(text, start)
        if not target or not (end := LINK_END.match(text, target.end())):
            return None
        url = re.sub(r'\\(.)', lambda m: m[1] if m[1] in punctuation else m[0], target[1])
        return url, end.end()

    depth = 0
    i = start
    while i < len(text):
        char = text[i]
        if char.isspace():
            break
        if char == '\\' and i + 1 < len(text) and text[i + 1] in punctuation:
            i += 2
            continue
        if char == '(':
            depth += 1
        elif char == ')':
            if not depth:
                break
            depth -= 1
        i += 1
    end = LINK_END.match(text, i)
    if depth or i == start or not end:
        return None
    return re.sub(r'\\(.)', lambda m: m[1] if m[1] in punctuation else m[0], text[start:i]), end.end()


def inline_links(text):
    """Yield label-end and destination-end offsets plus the decoded target."""
    depth = 0
    i = 0
    while i < len(text):
        char = text[i]
        if char == '\n':
            depth = 0
        elif char == '\\' and text[i + 1:i + 2] in ('[', ']', '\\', '`'):
            i += 2
            continue
        elif char == '`':
            # Inline-code contents are literal. Only a run of the same length
            # closes a span; an unmatched opener is just ordinary punctuation.
            opener = BACKTICKS_OR_EOL.match(text, i)
            i = opener.end()
            for token in BACKTICKS_OR_EOL.finditer(text, i):
                if token[0] == '\n':
                    break
                if token[0] == opener[0]:
                    i = token.end()
                    break
            continue
        elif char == '[':
            depth += 1
        elif char == ']' and depth:
            depth -= 1
            if text.startswith('(', i + 1) and (parsed := destination(text, i + 2)):
                url, end = parsed
                yield i, end, url
                i = end  # Skip the title, but keep any surrounding linked badge open.
                continue
        i += 1


def markdown_prose(path):
    """Exclude top-level fenced examples and HTML comment blocks from checks."""
    fence = None
    in_comment = False
    prose = []
    for line in path.read_text(encoding="utf-8-sig").split("\n"):
        if in_comment:
            in_comment = "-->" not in line
            continue
        match = re.fullmatch(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip(" \t"):
                fence = None
        elif re.match(r" {0,3}<!--", line):
            in_comment = "-->" not in line
        elif match and (match[1][0] == "~" or "`" not in match[2]):
            fence = match[1]
        else:
            prose.append(line)
    return "\n".join(prose)


def links(path):
    return [url for _, _, url in inline_links(markdown_prose(path))]


def anchors(path):
    text = markdown_prose(path)
    explicit = set(re.findall(r'\bid=["\']([^"\']+)["\']', text))
    # GitHub numbers duplicate headings independently of custom HTML anchors.
    headings = set()
    for heading in re.findall(r"^ {0,3}#{1,6}[ \t]+(.+)$", text, re.MULTILINE):
        # Slugs use the visible heading, not closing hashes or link destinations.
        heading = re.sub(r"[ \t]+#+[ \t]*$", "", heading).strip(" \t")
        for label_end, end, _ in reversed(list(inline_links(heading))):
            heading = heading[:label_end + 1] + heading[end:]
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        candidate, suffix = slug, 0
        while candidate in headings:
            suffix += 1
            candidate = f"{slug}-{suffix}"
        headings.add(candidate)
    return headings | explicit


# Historical research and generated website HTML are outside this Markdown check.
files = list(ROOT.glob("*.md"))
for folder in ("taxonomy", "patterns", "catalog", "updates", "guides", "examples"):
    files.extend((ROOT / folder).rglob("*.md"))
published = ROOT / "docs"
files.extend(published.rglob("*.md"))
for path in files:
    for link in links(path):
        parsed = urlsplit(link)
        if parsed.scheme or parsed.netloc:
            continue
        # In repository Markdown, GitHub resolves a leading slash from the
        # repository root. Pages Markdown is served under a project subpath.
        if parsed.path.startswith("/") and not path.is_relative_to(published):
            target = (ROOT / unquote(parsed.path).lstrip("/")).resolve()
        else:
            target = (path.parent / unquote(parsed.path)).resolve() if parsed.path else path
        if path.is_relative_to(published) and not target.is_relative_to(published):
            errors.append(f"{path.relative_to(ROOT)}: outside published docs: {link}")
        elif not target.is_relative_to(ROOT):
            errors.append(f"{path.relative_to(ROOT)}: outside repository: {link}")
        elif not target.exists():
            errors.append(f"{path.relative_to(ROOT)}: missing target {link}")
        elif parsed.fragment and target.suffix == ".md":
            if unquote(parsed.fragment) not in anchors(target):
                errors.append(f"{path.relative_to(ROOT)}: missing anchor {link}")


def external_web_links(path):
    targets = set()
    for url in links(path):
        scheme, separator, destination = url.partition("://")
        if separator and scheme.lower() in ("http", "https"):
            # URI schemes are case-insensitive; keep the actual destination intact.
            targets.add(scheme.lower() + separator + destination)
    return targets


english, chinese = (external_web_links(ROOT / name) for name in ("README.md", "README_zh.md"))
for url in sorted(english ^ chinese):
    errors.append(f"README language mismatch: {url}")


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def reject_non_json_number(token):
    # Python's decoder otherwise accepts constants that strict JSON readers reject.
    raise ValueError(f"invalid JSON number: {token}")


def unique_object(pairs):
    """Reject ambiguous catalog objects before the decoder discards a value."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON member: {key!r}")
        result[key] = value
    return result


for path in (ROOT / "catalog/entries.json", ROOT / "docs/data/entries.json"):
    try:
        data = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_non_json_number,
                          object_pairs_hook=unique_object)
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
