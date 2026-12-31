"""Read Markdown inline-link destinations used by both repository checks and site rendering."""
import html.entities
import re
from string import punctuation


PADDING = r"[ \t]*(?:\n[ \t]*)?"
SEPARATOR = r"(?:[ \t]+|[ \t]*\n[ \t]*)"
# A title may wrap within its paragraph, but a blank line ends it.
TITLE_BREAK = r"\n(?![ \t]*\n)"
TITLE_ESCAPE = rf"\\(?:.|{TITLE_BREAK})"
LINK_END = re.compile(rf"""(?:{SEPARATOR}(?P<title>"(?:{TITLE_ESCAPE}|[^"\\\n]|{TITLE_BREAK})*"|'(?:{TITLE_ESCAPE}|[^'\\\n]|{TITLE_BREAK})*'|\((?:{TITLE_ESCAPE}|[^()\\\n]|{TITLE_BREAK})*\)))?{PADDING}\)""")


ANGLE_DESTINATION = re.compile(r"<((?:\\[^\r\n]|[^<>\\\r\n])*)>")


# Decode after locating the destination boundaries so that entity punctuation
# cannot close a link. Consume backslash escapes and entities in a single pass.
DESTINATION_ESCAPE = re.compile(
    r'\\(.)|&(?:([A-Za-z][A-Za-z0-9]*)|#([0-9]{1,7})|#[xX]([0-9A-Fa-f]{1,6}));'
)


def decode_destination(raw):
    def replace(match):
        escaped, name, decimal, hexadecimal = match.groups()
        if escaped is not None:
            return escaped if escaped in punctuation else match[0]
        if name is not None:
            return html.entities.html5.get(name + ';', match[0])
        point = int(decimal) if decimal is not None else int(hexadecimal, 16)
        if point == 0 or point > 0x10FFFF or 0xD800 <= point <= 0xDFFF:
            return '\uFFFD'
        return chr(point)

    return DESTINATION_ESCAPE.sub(replace, raw)


# These starts interrupt an open GFM paragraph at indent zero through three.
# Do not turn a following quote, list, heading or HTML block into a destination.
OPEN_PADDING = re.compile(r'[ \t]*(?:\n([ \t]*))?')
INTERRUPTS_LINK = re.compile(
    r'>|#{1,6}(?=[ \t\n]|$)|(?:[-+*]|0{0,8}1[.)])(?=[ \t\n]|$)|'
    r'<(?:!--|\?|!\[(?-i:CDATA)\[|![A-Za-z])|'
    r'<(?:pre|script|style|textarea)(?=[ \t\n>]|$)|'
    r'</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|'
    r'dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|'
    r'h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|'
    r'optgroup|option|p|param|search|section|summary|table|tbody|td|'
    r'tfoot|th|thead|title|tr|track|ul)(?=[ \t\n>]|/>|$)', re.I | re.ASCII,
)


# Setext underlines, thematic breaks and fenced blocks also end the paragraph.
TITLE_BLOCK_END = re.compile(
    r'(?:-+|=+|(?:-[ \t]*){3,}|(?:\*[ \t]*){3,}|(?:_[ \t]*){3,}|'
    r'\x60{3,}[^\x60\n]*|~{3,}[^\n]*)[ \t]*(?=\n|$)'
)
EMPTY_LIST_MARKER = re.compile(r'(?:[-+*]|0{0,8}1[.)])[ \t]*(?=\n|$)')


def link_end(text, start):
    end = LINK_END.match(text, start)
    if end is None:
        return None
    if title := end['title']:
        for line in re.finditer(r'\n([ \t]*)', title):
            pos = end.start('title') + line.end()
            if len(line[1].expandtabs(4)) <= 3 and (
                TITLE_BLOCK_END.match(text, pos) or
                (INTERRUPTS_LINK.match(text, pos) and not EMPTY_LIST_MARKER.match(text, pos))
            ):
                return None
    return end


def link_destination(text, start):
    """Read an angle-delimited or balanced bare URL, then skip an optional title."""
    padding = OPEN_PADDING.match(text, start)
    start = padding.end()
    indent = padding[1]
    if indent is not None and len(indent.expandtabs(4)) <= 3 and INTERRUPTS_LINK.match(text, start):
        return None
    if text.startswith(')', start):
        # An empty href is still a link and must reach the caller's validation.
        return '', start + 1
    if text.startswith('<', start):
        target = ANGLE_DESTINATION.match(text, start)
        if not target or not (end := link_end(text, target.end())):
            return None
        return decode_destination(target[1]), end.end()

    depth = 0
    escaped = False
    for i in range(start, len(text)):
        char = text[i]
        if escaped:
            escaped = False
        # Bare Markdown destinations exclude only ASCII space and control characters.
        elif char <= ' ' or char == '\x7f':
            break
        elif char == '\\' and i + 1 < len(text) and text[i + 1] in punctuation:
            escaped = True
        elif char == '(':
            depth += 1
        elif char == ')':
            if depth == 0:
                break
            depth -= 1
    else:
        return None
    end = link_end(text, i)
    if depth or i == start or end is None:
        return None
    return decode_destination(text[start:i]), end.end()
