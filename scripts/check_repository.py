"""Offline checks for the maintained Markdown list; run with Python 3."""
import json
import posixpath
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_destination import link_destination

ROOT = Path(__file__).resolve().parents[1]
BACKTICKS_OR_EOL = re.compile(r"`+|\n")
BACKTICKS_OR_BLANK = re.compile(r"`+|\n[ \t]*\n")
# Match whole tags, including quoted attributes, rather than scanning their text.
HTML_TOKEN = re.compile(
    r"""\\[\\`<]|`+|<!--.*?(?:-->|\Z)|</?[A-Za-z][A-Za-z0-9-]*(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*>""",
    re.DOTALL,
)
# Markdown syntax inside a complete inline HTML tag is literal attribute text.
# Require the actual same-line tag grammar so malformed tags remain prose.
INLINE_HTML_TAG = re.compile(
    r"""<[A-Za-z][A-Za-z0-9-]*(?:[ \t]+[A-Za-z_:][A-Za-z0-9_.:-]*(?:[ \t]*=[ \t]*(?:[^ \t\r\n"'=<>\x60]+|"[^"\r\n]*"|'[^'\r\n]*'))?)*[ \t]*/?>|</[A-Za-z][A-Za-z0-9-]*[ \t]*>"""
)
errors = []


def after_backticks(text, opener, boundaries=BACKTICKS_OR_EOL):
    """Skip a matching code span up to the caller's line or paragraph boundary."""
    for token in boundaries.finditer(text, opener.end()):
        if token[0].startswith('\n'):
            break
        if token[0] == opener[0]:
            return token.end()
    return opener.end()


def inline_links(text):
    """Yield label-end and destination-end offsets plus the decoded target."""
    depth = 0
    i = 0
    while i < len(text):
        char = text[i]
        if char == '\n':
            depth = 0
        elif char == '\\' and text[i + 1:i + 2] in ('[', ']', '<', '\\', '`'):
            i += 2
            continue
        elif char == '`':
            # Inline-code contents are literal. Only a run of the same length
            # closes a span; an unmatched opener is just ordinary punctuation.
            i = after_backticks(text, BACKTICKS_OR_EOL.match(text, i))
            continue
        elif char == '<' and (tag := INLINE_HTML_TAG.match(text, i)):
            i = tag.end()
            continue
        elif char == '[':
            depth += 1
        elif char == ']' and depth:
            depth -= 1
            if text.startswith('(', i + 1) and (parsed := link_destination(text, i + 2)):
                url, end = parsed
                yield i, end, url
                i = end  # Skip the title, but keep any surrounding linked badge open.
                continue
        i += 1


def markdown_sections(path):
    """Yield uninterrupted prose; a removed example or comment ends a section."""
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
            continue
        if prose:
            yield "\n".join(prose)
            prose.clear()
    if prose:
        yield "\n".join(prose)


def links(path):
    return [url for section in markdown_sections(path) for _, _, url in inline_links(section)]


class FragmentTargets(HTMLParser):
    """An element id or an anchor's legacy name can be a fragment target."""

    def __init__(self):
        super().__init__()
        self.targets = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if value and (key == "id" or (tag == "a" and key == "name")):
                self.targets.add(value)


def published_html_anchors(path):
    parser = FragmentTargets()
    parser.feed(path.read_text(encoding="utf-8-sig"))
    parser.close()
    return parser.targets


def explicit_anchors(text):
    parser = FragmentTargets()
    pos = 0
    while token := HTML_TOKEN.search(text, pos):
        pos = token.end()
        if token[0].startswith("`"):
            pos = after_backticks(text, token, BACKTICKS_OR_BLANK)
        elif token[0].startswith("<") and not token[0].startswith("<!--"):
            parser.feed(token[0])
    parser.close()
    return parser.targets


def anchors(path):
    sections = list(markdown_sections(path))
    explicit = {anchor for section in sections for anchor in explicit_anchors(section)}
    text = "\n".join(sections)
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
# GitHub Pages serves this repository's docs/ tree at this URL path (.github/PAGES.md).
pages_mount = "/awesome-jev"
files.extend(published.rglob("*.md"))
# The checker is a single read-only pass; reuse a document's anchors
# across fragment checks, including equivalent resolved relative paths.
anchor_cache = {}
for path in files:
    for link in links(path):
        try:
            parsed = urlsplit(link)
        except ValueError:
            errors.append(f"{path.relative_to(ROOT)}: invalid link URL: {link}")
            continue
        if parsed.scheme or parsed.netloc:
            continue
        # In repository Markdown, GitHub resolves a leading slash from the
        # repository root. Pages Markdown is served under a project subpath.
        decoded = unquote(parsed.path)
        if "\x00" in decoded:
            errors.append(f"{path.relative_to(ROOT)}: invalid link path: {link}")
            continue
        if parsed.path.startswith("/"):
            if path.is_relative_to(published):
                # Resolve URL dot segments before mapping the project into docs/.
                decoded = posixpath.normpath(decoded)
                if decoded != pages_mount and not decoded.startswith(pages_mount + "/"):
                    errors.append(f"{path.relative_to(ROOT)}: outside published docs: {link}")
                    continue
                target = (published / decoded[len(pages_mount):].lstrip("/")).resolve()
            else:
                target = (ROOT / decoded.lstrip("/")).resolve()
        else:
            target = (path.parent / decoded).resolve() if parsed.path else path
        if path.is_relative_to(published) and not target.is_relative_to(published):
            errors.append(f"{path.relative_to(ROOT)}: outside published docs: {link}")
        elif not target.is_relative_to(ROOT):
            errors.append(f"{path.relative_to(ROOT)}: outside repository: {link}")
        elif not target.exists():
            errors.append(f"{path.relative_to(ROOT)}: missing target {link}")
        elif parsed.fragment and target.is_file():
            if target.suffix == ".md":
                reader, fragment = anchors, unquote(parsed.fragment)
            elif target.is_relative_to(published) and target.suffix.lower() in (".htm", ".html"):
                # A text directive is not part of the element ID. HTML also has a top-of-page target.
                reader = published_html_anchors
                fragment = unquote(parsed.fragment.split(":~:", 1)[0])
                if not fragment or fragment.lower() == "top":
                    continue
            else:
                continue
            if target not in anchor_cache:
                anchor_cache[target] = reader(target)
            if fragment not in anchor_cache[target]:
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


def has_web_url(value):
    """Check URL structure offline; this does not establish reachability."""
    if not has_text(value) or any(char.isspace() for char in value):
        return False
    try:
        parsed = urlsplit(value)
        # Accessing .port validates an explicit port's syntax and range.
        _ = parsed.port
        host = parsed.hostname
        if parsed.scheme not in ("http", "https") or not host:
            return False
        # HTTP(S) domain names are percent-decoded before navigation.
        # A colon in a parsed IP literal is structural, not a domain delimiter.
        if ":" not in host:
            for char in unquote(host):
                if ord(char) <= 0x20 or ord(char) == 0x7f or char in "#%/:<>?@[\\]^|":
                    return False
        return True
    except ValueError:
        return False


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
            elif not any(has_web_url(entry.get(key)) for key in ("repo_url", "site_url", "post_url")):
                errors.append(f"{path.relative_to(ROOT)}: entry {index} needs an absolute HTTP(S) resource link")
    except (ValueError, OSError) as error:
        errors.append(f"{path.relative_to(ROOT)}: {error}")

if errors:
    raise SystemExit("\n".join(errors))
print(f"Passed: local Markdown links in {len(files)} files, bilingual external links, catalog JSON.")
