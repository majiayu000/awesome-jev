"""Render the complete Markdown catalog as a searchable, crawlable static page."""
import argparse
import html
import json
import re
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from markdown_destination import link_destination

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://majiayu000.github.io/awesome-jev/'
REPO = 'https://github.com/majiayu000/awesome-jev/blob/main/'

CATEGORY_INTROS = {
    'official': '从官方文档、快速入门、API 说明和模型局限开始了解 Jev。',
    'sdks': '查找 JavaScript、TypeScript、Python 等语言的 SDK 和客户端，选择适合项目的接入方式。',
    'integrations': '浏览模型网关、框架适配器和服务集成，了解 Jev 如何进入现有技术栈。',
    'agents': '查找模型路由、代码审查、工单分类与智能体检查工具，了解判断结果如何进入工作流。',
    'browser': '浏览网页自动化、DOM 操作、OCR 与电脑控制项目，比较它们的输入和执行方式。',
    'apps': '探索搜索、内容处理、个人工具等应用，查看 Jev 在实际产品中承担的任务。',
    'games': '浏览游戏智能体、模拟环境和交互实验，观察结构化状态如何用于动作选择。',
    'demos': '从演示、教程和小型示例入手，了解输入、问题、模型结果和程序处理的完整过程。',
    'research': '查找评测、开源实现和研究资料；比较结果时注意数据、模型版本与测试条件。',
    'lists': '探索其他社区清单和资料目录，寻找更多 Jev 与 TypeSafe System One 的相关资源。',
    'articles': '阅读发布介绍、技术文章与社区讨论；作者经验与性能主张需要结合原始材料判断。',
}


LINK_CELL_TOKEN = re.compile(r"\\[\\`!<\[\]]|`+|<!--|!?\[|\]")
BACKTICKS = re.compile(r"`+")


def catalog_link_spans(text):
    """Yield (start, end, label, destination) for actual inline links."""
    # Track nested labels so an image contributes alt text to a containing
    # hyperlink, but its image source never becomes a navigation target.
    labels = []
    pos = 0
    while token := LINK_CELL_TOKEN.search(text, pos):
        pos = token.end()
        if token[0].startswith('\\'):
            continue  # Escaped punctuation is literal.
        if token[0].startswith('`'):
            # Only a run of exactly the opener's length closes a code span.
            # An unmatched opener is literal and does not hide later links.
            for closer in BACKTICKS.finditer(text, pos):
                if closer[0] == token[0]:
                    pos = closer.end()
                    break
            continue
        if token[0] == '<!--':
            # Ignore link-shaped text inside a complete inline HTML comment.
            # An unmatched opener in a table cell is ordinary text.
            end = text.find('-->', pos)
            if end != -1:
                pos = end + 3
            continue
        if token[0] in ('[', '!['):
            labels.append((token.start(), pos, []))
            continue
        if not labels:
            continue
        opening, label_start, images = labels.pop()
        if not text.startswith('(', pos) or not (parsed := link_destination(text, pos + 1)):
            if labels:
                labels[-1][2].extend(images)  # Plain brackets inside another label.
            continue
        url, pos = parsed
        parts = []
        for start, end, alt in images:
            parts.extend((text[label_start:start], alt))
            label_start = end
        parts.append(text[label_start:token.start()])
        label = ''.join(parts)
        if text[opening] == '!':
            if labels:
                labels[-1][2].append((opening, pos, label))
        elif not any(text[parent] == '!' for parent, _, _ in labels):
            # Links cannot contain another link. Images, however, can be linked.
            labels.clear()
            yield opening, pos, label, url


def catalog_links(text):
    for _, _, label, url in catalog_link_spans(text):
        yield label or url, url


RAW_BLOCK_START = re.compile(r' {0,3}<(?:pre|script|style|textarea)(?:[ \t>]|$)', re.I | re.ASCII)
RAW_BLOCK_END = re.compile(r'</(?:pre|script|style|textarea)>', re.I | re.ASCII)


# Type-6 HTML blocks end at the next blank line, not at a closing tag.
# The catalog's explicit <a id="..."></a> anchors are not type-6 tags.
HTML_BLOCK_START = re.compile(
    r' {0,3}</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|'
    r'dd|details|dialog|dir|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|'
    r'h[1-6]|head|header|hr|html|iframe|legend|li|link|main|menu|menuitem|nav|noframes|ol|'
    r'optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th|thead|title|tr|'
    r'track|ul)(?=[ \t>]|/>|$)', re.I | re.ASCII,
)


def prose_lines(markdown):
    """Yield top-level lines outside code fences, preformatted examples and comments."""
    fence = None
    item_fence = None
    in_comment = in_raw = in_html = False
    # Markdown lines end at CR, LF or CRLF, not Unicode text separators.
    for line in re.split(r'\r\n?|\n', markdown):
        if item_fence is not None:
            # A list-contained fence ends at its closing delimiter or at the
            # end of its list item. Reprocess a dedented line at document scope.
            indent, delimiter = item_fence
            expanded = line.expandtabs(4)
            if not expanded.strip(' ') or expanded.startswith(' ' * indent):
                closing = re.fullmatch(r' {0,3}(`+|~+) *', expanded[indent:])
                if closing and closing[1].startswith(delimiter):
                    item_fence = None
                continue
            item_fence = None
        if in_raw:
            in_raw = RAW_BLOCK_END.search(line) is None
            continue
        if in_html:
            in_html = bool(line.strip(' \t'))
            continue
        if in_comment:
            in_comment = '-->' not in line
            continue
        match = re.fullmatch(r' {0,3}(`{3,}|~{3,})(.*)', line)
        if fence is not None:
            if match and match[1].startswith(fence) and not match[2].strip(' \t'):
                fence = None
        elif RAW_BLOCK_START.match(line):
            yield ''  # A GFM type-1 HTML block interrupts a table.
            in_raw = RAW_BLOCK_END.search(line) is None
        elif HTML_BLOCK_START.match(line):
            yield ''  # Literal HTML ends a table but may contain Markdown-looking rows.
            in_html = True
        elif re.match(r' {0,3}<!--', line):
            yield ''  # A comment interrupts any preceding table.
            in_comment = '-->' not in line
        elif match and (match[1][0] == '~' or '`' not in match[2]):
            yield ''  # A fenced block also ends a table.
            fence = match[1]
        elif item := re.fullmatch(r'( {0,3}(?:[-+*]|[0-9]{1,9}[.)]) {1,4})(`{3,}|~{3,})(.*)',
                                  line.expandtabs(4)):
            if item[2][0] == '~' or '`' not in item[3]:
                yield ''
                item_fence = len(item[1]), item[2]
            else:
                yield line
        else:
            yield line


PARAGRAPH_BOUNDARY = re.compile(
    r' {0,3}(?:#{1,6}(?:\s|$)|>|[-+*]\s|\d{1,9}[.)]\s|'
    r'(?:-{3,}|={3,})\s*$|<(?:/|[a-zA-Z!]))|^(?: {4}|\t)')
INLINE_TOKENS = re.compile(r'\\[^\w\s]|\x60+|<!--')
TABLE_RULE = re.compile(r'\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$')


def catalog_prose_lines(markdown):
    """Exclude whole lines inside complete inline comments in catalog paragraphs."""
    lines = list(prose_lines(markdown))
    if '<!--' not in markdown:
        yield from lines
        return

    def filtered(group):
        block = '\n'.join(group)
        if '<!--' not in block:
            return group
        pos = 0
        hidden = set()
        while token := INLINE_TOKENS.search(block, pos):
            pos = token.end()
            if token[0][0] == '\\':
                continue
            if token[0][0] == '\x60':
                closer = next((run for run in BACKTICKS.finditer(block, pos)
                               if run[0] == token[0]), None)
                if closer:
                    pos = closer.end()
                continue
            end = block.find('-->', pos)
            if end == -1:
                continue
            before = block.count('\n', 0, token.start())
            after = before + block.count('\n', token.start(), end)
            # A GFM table cell is a separate inline parsing context.
            # An opener inside a row must not hide a following resource row.
            if '|' not in group[before]:
                hidden.update(range(before + 1, after))
            pos = end + 3
        return [line if n not in hidden else '' for n, line in enumerate(group)]

    group = []
    for n, line in enumerate(lines):
        starts_table = n + 1 < len(lines) and '|' in line and TABLE_RULE.fullmatch(lines[n + 1])
        if not line.strip() or starts_table or PARAGRAPH_BOUNDARY.match(line):
            yield from filtered(group)
            group = []
            yield line
        else:
            group.append(line)
    yield from filtered(group)


def catalog_records(markdown):
    """Yield source lines and resource fields; outer pipes are optional in a table."""
    after_header = in_table = False
    for line in catalog_prose_lines(markdown):
        row = line.lstrip(' ')
        if ('|' not in row or len(line) - len(row) > 3 or row.startswith('\t')
                or re.match(r'(?:#{1,6}(?:\s|$)|>|[-+*]\s|\d{1,9}[.)]\s)', row)):
            after_header = in_table = False
            yield line, None
            continue
        bordered = row.startswith('|')
        cells = re.split(r'(?<!\\)\|', row.removeprefix('|'))
        if len(cells) > 1 and not cells[-1].strip():
            cells.pop()
        fields = [cell.replace(r'\|', '|').strip() for cell in cells]
        if fields == ['项目或资源', '说明', '链接']:
            after_header, in_table = True, False
            continue
        if len(fields) == 3 and all(re.fullmatch(r':?-+:?', field) for field in fields):
            in_table, after_header = after_header, False
            continue
        after_header = False
        # Keep standalone explicitly bordered rows supported by the existing catalog.
        yield line, fields if bordered or in_table else None


def resource_host(url):
    """Return the display host only for a usable HTTP(S) authority."""
    try:
        parsed = urlsplit(url)
        # urlsplit delays validation of an explicit port until it is accessed.
        _ = parsed.port
        host = parsed.hostname
        if (parsed.scheme in ('https', 'http') and host
                and not any(char.isspace() for char in unquote(host))
                and not (parsed.username or parsed.password)):
            return host
    except ValueError:
        pass
    raise ValueError(f'Invalid resource URL: {url}')


def translation_key(url):
    """Return the shared identity key for translations and primary resources."""
    origin = re.match(r'(https?)://([^/?#]+)', url, re.ASCII | re.IGNORECASE)
    if not origin:
        return None
    scheme, authority = origin.groups()
    # Fold ASCII DNS names only; other authority forms can contain case-sensitive
    # text (for example an IPv6 zone ID).
    if re.fullmatch(r'[A-Za-z0-9.-]+(?::[0-9]+)?', authority):
        authority = authority.lower()
    default_port = '443' if scheme.lower() == 'https' else '80'
    explicit = re.fullmatch(r'([^][:@\s]+|\[[^][\s]+\]):0*' + default_port, authority)
    if explicit:
        try:
            resource_host(url)
        except ValueError:
            pass  # Keep malformed authorities distinct.
        else:
            authority = explicit[1]
    suffix = url[origin.end():]
    # A bare origin has the same root path as '/', including before '?' or '#'.
    if not suffix.startswith('/'):
        suffix = '/' + suffix
    # Match browser navigation for dot segments, without resolving query/fragment
    # text or dropping repeated slashes or the trailing slash of a directory.
    path, tail = re.match(r'([^?#]*)(.*)', suffix, re.DOTALL).groups()
    # In HTTP(S) URLs a literal backslash is also a path separator.
    segments = path.replace('\\', '/')[1:].split('/')
    normalized = []
    for index, segment in enumerate(segments):
        dots = segment.lower().replace('%2e', '.')
        if dots not in ('.', '..'):
            normalized.append(segment)
            continue
        if dots == '..' and normalized:
            normalized.pop()
        if index == len(segments) - 1:
            normalized.append('')
    suffix = '/' + '/'.join(normalized) + tail
    # UTF-8 HTML links serialize non-ASCII path, query and fragment text as escapes.
    # Preserve existing escapes and all ASCII delimiters, including encoded slashes.
    suffix = re.sub(r'[^\x00-\x7f]+', lambda match: quote(match[0], safe=''), suffix)
    # Hex digit case changes no octet; never decode reserved delimiters.
    suffix = re.sub(r'%[0-9A-Fa-f]{2}', lambda match: match[0].upper(), suffix)
    return f'{scheme.lower()}://{authority}{suffix}'


# These introduce a block rather than another line of the resource description.
DESCRIPTION_BLOCK = re.compile(
    r'(?:[-+*]|\d{1,9}[.)]|#{1,6})(?:\s|$)|[><]|=+$|'
    r'(?:-\s*){3,}$|(?:\*\s*){3,}$|(?:_\s*){3,}$'
)


DESCRIPTION_TOKEN = re.compile(r"\\+(?=`)|`+")


def description_html(text):
    """Render inline code; keep the rest of a catalog summary as plain text."""
    parts = []
    pos = 0
    while token := DESCRIPTION_TOKEN.search(text, pos):
        parts.append(html.escape(text[pos:token.start()]))
        pos = token.end()
        if token[0].startswith('\\'):
            parts.append('\\' * (len(token[0]) // 2))
            if len(token[0]) % 2:
                parts.append('`')  # Escapes the first backtick, not the entire run.
                pos += 1
            continue
        # Inside a code span, backslashes are literal and only an equally
        # long run closes it. An unmatched opener is ordinary text.
        closer = next((run for run in BACKTICKS.finditer(text, pos)
                       if run[0] == token[0]), None)
        if closer is None:
            parts.append(token[0])
            continue
        code = text[pos:closer.start()]
        if code.startswith(' ') and code.endswith(' ') and code.strip(' '):
            code = code[1:-1]
        parts.append(f'<code>{html.escape(code)}</code>')
        pos = closer.end()
    parts.append(html.escape(text[pos:]))
    return ''.join(parts)


def chinese_descriptions(readme):
    descriptions = {}
    active = None
    for line in prose_lines(readme):
        # A hard-wrapped paragraph in a "- " item normally uses a two-space
        # hanging indent. Stop at block boundaries rather than consuming notes
        # or examples that happen to follow a featured resource.
        if active is not None and line.startswith('  '):
            tail = line[2:].rstrip()
            if tail and not tail[0].isspace() and not DESCRIPTION_BLOCK.match(tail):
                descriptions[active] = descriptions[active].rstrip() + ' ' + tail
                continue
        active = None
        if not line.startswith('- ['):
            continue
        first = next(catalog_link_spans(line), None)
        if first and first[0] == 2 and first[2]:
            _, end, _, url = first
            if line.startswith(' - ', end) and (key := translation_key(url)):
                descriptions[key] = line[end + 3:]
                active = key
    return descriptions


def unexpected_category_pages(paths, docs, outputs):
    """Compare native filesystem paths with the POSIX keys used for site URLs."""
    keys = (path.relative_to(docs).as_posix() for path in paths)
    return sorted(key for key in keys if key not in outputs)


def homepage_template(categories):
    """Offer curated entry points only when their category page will be published."""
    topics = (
        ('sdks', 'INTEGRATE', '接入 Jev', 'SDK、客户端与集成'),
        ('agents', 'AUTOMATE', '构建智能体', '路由、代码审查与工具调用'),
        ('browser', 'INTERACT', '操作浏览器', '浏览器与电脑操作项目'),
        ('research', 'EVALUATE', '理解能力边界', '评测、对比与开源实现'),
    )
    tiles = ''.join(
        f'<a href="categories/{key}.html"><span>{i:02} / {theme}</span>'
        f'<strong>{label} <i>↗</i></strong><p>{description}</p></a>'
        for i, (key, theme, label, description) in enumerate(
            (topic for topic in topics if topic[0] in categories), start=1)
    )
    strip = f'<section class="topic-strip shell" aria-label="按用途探索">{tiles}</section>' if tiles else ''

    next_steps = (
        ('sdks', '选择 SDK'),
        ('agents', '寻找路由工具'),
        (None, '设计回退与路由'),
        ('research', '阅读评测与局限'),
    )
    links = []
    for key, label in next_steps:
        if key is not None and key not in categories:
            continue
        target = f'categories/{key}.html' if key else REPO + 'patterns/routing.md'
        links.append(f'<a href="{target}">{label}</a>')
    return TEMPLATE.replace('__TOPIC_STRIP__', strip).replace('__NEXT_STEPS__', ' · '.join(links))


def build():
    cards, categories = [], {}
    resources = []
    primary_sources = {}
    # Reuse maintained Chinese descriptions instead of a second translation database.
    chinese = chinese_descriptions((ROOT / 'README_zh.md').read_text(encoding='utf-8'))
    pending_id = category_id = category = ''
    for line, fields in catalog_records((ROOT / 'catalog/FULL.md').read_text(encoding='utf-8')):
        if match := re.fullmatch(r'<a id="([^"]+)"></a>', line):
            pending_id, category_id = match[1], ''
        elif re.fullmatch(r' {0,3}#(?:[ \t]+.*)?', line):
            # A document-level heading ends any preceding category or pending anchor.
            pending_id = category_id = ''
        elif match := re.fullmatch(r' {0,3}##([ \t].*)?', line):
            # Each level-two heading starts a fresh section. An ordinary prose
            # section is fine, but its rows must not inherit the previous page.
            category_id, pending_id = pending_id, ''
            if category_id:
                if category_id in categories:
                    raise ValueError(f'Duplicate category id: {category_id}')
                # ATX closing hashes are markup only after a space or tab.
                category = re.sub(r'[ \t]+#+[ \t]*$', '', match[1] or '').strip()
                if not category:
                    raise ValueError(f'Missing category title: {category_id}')
                categories[category_id] = category
        elif fields is not None:
            if not category_id:
                # A prose introduction can include unrelated tables.
                if len(fields) == 3 and next(catalog_links(fields[2]), None) is not None:
                    raise ValueError(f'Resource row needs a category anchor and heading: {line}')
                continue
            if len(fields) != 3:
                raise ValueError(f'Unexpected catalog row: {line}')
            name, description, raw_links = fields
            if not name:
                raise ValueError(f'Missing resource name: {line}')
            if not description:
                raise ValueError(f'Missing resource description: {line}')
            links = list(catalog_links(raw_links))
            if not links:
                raise ValueError(f'Missing resource link: {name}')
            primary = links[0][1]
            domain = resource_host(primary)
            source = f'{name} ({category_id})'
            # The same DNS origin can be written with different case or an omitted root slash.
            # Preserve the submitted URL in cards, diagnostics and JSON.
            primary_key = translation_key(primary) or primary
            if primary_key in primary_sources:
                raise ValueError(f'Duplicate primary resource URL: {primary}: '
                                 f'{primary_sources[primary_key]} and {source}')
            primary_sources[primary_key] = source
            for _, url in links[1:]:
                resource_host(url)
            # Secondary links can be shared documentation or an upstream project.
            translated = chinese.get(translation_key(primary), '')
            # Export the same validated row as the card; the old JSON files are snapshots.
            resources.append({
                'category_id': category_id, 'category': category, 'name': name,
                'description': description, 'description_zh': translated or None,
                'links': [{'label': label, 'url': url} for label, url in links],
            })
            translation_html = f'<p class="resource-zh" lang="zh-CN">{description_html(translated)}</p>' if translated and translated != description else ''
            # Keep each footer link meaningful outside the card's reading order.
            link_html = ' · '.join(
                f'<a aria-label="{html.escape(label + "：" + name, quote=True)}" '
                f'href="{html.escape(url, quote=True)}">{html.escape(label)}</a>' for label, url in links
            )
            card = f'<article class="card" data-category="{html.escape(category_id, quote=True)}"><div class="resource-body"><div class="resource-heading"><span class="resource-initial" aria-hidden="true">{html.escape(name[:1].upper())}</span><span class="category">{html.escape(category)}</span></div><h3><a href="{html.escape(primary, quote=True)}">{html.escape(name)}</a></h3>{translation_html}<p>{description_html(description)}</p></div><div class="resource-footer"><span class="resource-domain">{html.escape(domain)}</span><div class="resource-links">{link_html}</div></div></article>'
            cards.append((category_id, card))
    if not cards:
        raise ValueError('The catalog is empty')

    def render(template, scope='', prefix=''):
        choices = {scope: categories[scope]} if scope else categories
        options = ''.join(f'<option value="{key}">{html.escape(value)}</option>' for key, value in choices.items())
        buttons = ''.join(f'<button type="button" data-category="{key}" aria-pressed="false">{html.escape(value)}</button>' for key, value in choices.items())
        directory = '<details class="category-picker"><summary>按分类浏览专页</summary><nav class="category-directory" aria-label="分类专页">' + ''.join(
            f'<a href="{prefix}categories/{key}.html"' + (' aria-current="page"' if key == scope else '') + f'>{html.escape(value)} ↗</a>'
            for key, value in categories.items()) + '</nav></details>'
        rendered = template.replace('__CATEGORY_OPTIONS__', options).replace('__CATEGORY_BUTTONS__', buttons)
        rendered = rendered.replace('__RESOURCE_CARDS__', ''.join(card for key, card in cards if not scope or key == scope))
        return rendered.replace('__CATEGORY_DIRECTORY__', directory)

    outputs = {'index.html': render(homepage_template(categories))}
    # Reuse the site's head, navigation, catalog controls and footer on category pages.
    head = TEMPLATE.split('<main>')[0]
    catalog = '<section id="resources"' + TEMPLATE.split('<section id="resources"', 1)[1].split('<section id="learn"', 1)[0]
    footer = '<footer class="site-footer">' + TEMPLATE.split('<footer class="site-footer">', 1)[1]
    for key, label in categories.items():
        title = f'Jev {label} — Awesome Jev'
        description = CATEGORY_INTROS[key]
        canonical = SITE + f'categories/{key}.html'
        category_head = re.sub(r'<title>.*?</title>', lambda _: f'<title>{html.escape(title)}</title>', head)
        for attribute, value in [('name="description"', description), ('property="og:title"', title), ('property="og:description"', description), ('name="twitter:title"', title), ('name="twitter:description"', description)]:
            category_head = re.sub(f'(<meta {attribute} content=")[^"]*(")', lambda m: m[1] + html.escape(value, quote=True) + m[2], category_head)
        category_head = category_head.replace(f'rel="canonical" href="{SITE}"', f'rel="canonical" href="{canonical}"').replace(f'property="og:url" content="{SITE}"', f'property="og:url" content="{canonical}"')
        category_head = category_head.replace('href="css/', 'href="../css/').replace('src="js/', 'src="../js/').replace('href="index.html"', 'href="../index.html"').replace('href="#featured"', 'href="../index.html#featured"').replace('href="#learn"', 'href="../index.html#learn"')
        intro = f'<section class="category-intro shell"><a class="text-link" href="../index.html#resources">← 返回完整目录</a><p class="eyebrow">EXPLORE JEV</p><h1>{html.escape(label)}</h1><p>{html.escape(description)}</p></section>'
        category_catalog = catalog.replace('找到你需要的下一步。', '浏览本分类资源。')
        # The page is already scoped. Keep the select for the shared script, outside the tab order.
        category_catalog = category_catalog.replace('class="mobile-category"', 'hidden')
        category_catalog = re.sub(r'<div class="category-buttons".*?</div>', '', category_catalog)
        category_catalog = category_catalog.replace('id="grid" class=', f'id="grid" data-label="{html.escape(label)}" class=')
        outputs[f'categories/{key}.html'] = render(category_head + '<main>' + intro + category_catalog + '</main>' + footer, key, '../')
    locations = ''.join(f'  <url><loc>{SITE + (name if name != "index.html" else "")}</loc></url>\n' for name in outputs)
    outputs['sitemap.xml'] = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + locations + '</urlset>\n'
    # Keep robots next to the published sitemap so GitHub Pages serves an explicit allow + sitemap pointer.
    outputs['robots.txt'] = (
        'User-agent: *\n'
        'Allow: /\n'
        '\n'
        'User-agent: Googlebot\n'
        'Allow: /\n'
        '\n'
        f'Sitemap: {SITE}sitemap.xml\n'
    )
    # Short machine-readable map for LLM crawlers (mirrors repo-root llms.txt).
    outputs['llms.txt'] = (ROOT / 'llms.txt').read_text(encoding='utf-8')
    outputs['data/catalog.json'] = json.dumps(
        {'schema_version': 1, 'resources': resources}, ensure_ascii=False, indent=2) + '\n'
    return outputs

TEMPLATE = '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#f3f0e9">
<title>Awesome Jev — 开源项目、工具与实践</title>
<meta name="description" content="查找 Jev / TypeSafe System One 的开源项目、SDK、浏览器自动化、教程与评测。从入门精选到完整资源目录，按用途探索。">
<meta name="google-site-verification" content="RU2-TUFIhPM_cDASRGjQicB0VysuuAHV3V9HiHZ9Yn0" />
<link rel="canonical" href="https://majiayu000.github.io/awesome-jev/">
<meta property="og:type" content="website"><meta property="og:site_name" content="Awesome Jev"><meta property="og:title" content="Awesome Jev — 开源项目、工具与实践">
<meta property="og:description" content="从一次判断，到一个项目。探索 Jev 的 SDK、开源工具、教程与评测。"><meta property="og:url" content="https://majiayu000.github.io/awesome-jev/">
<meta property="og:image" content="https://majiayu000.github.io/awesome-jev/social-preview.png"><meta property="og:image:width" content="1280"><meta property="og:image:height" content="640"><meta property="og:image:alt" content="Awesome Jev 项目目录与路径选择概念插画">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="Awesome Jev"><meta name="twitter:description" content="Jev projects, SDKs, tutorials and evaluations."><meta name="twitter:image" content="https://majiayu000.github.io/awesome-jev/social-preview.png">
<link rel="stylesheet" href="css/style.css"><script src="js/app.js" defer></script>
</head>
<body>
<a class="skip" href="#resources">跳至资源目录</a>
<header class="site-header shell"><a class="brand" href="index.html" aria-label="Awesome Jev 首页"><span class="brand-mark" aria-hidden="true">j/</span><span>awesome jev<small>A COMMUNITY FIELD GUIDE</small></span></a><nav aria-label="主导航"><a href="#featured">精选</a><a href="#resources">目录</a><a href="#learn">入门</a><a href="https://github.com/majiayu000/awesome-jev/blob/main/README.md" lang="en">EN</a></nav><a class="github-link" href="https://github.com/majiayu000/awesome-jev">GitHub <span>↗</span></a></header>
<main>
<section class="hero shell" aria-labelledby="hero-title">
<div class="hero-copy"><p class="eyebrow"><span class="live-dot"></span> THE JEV EXPLORER</p><h1 id="hero-title">从一次判断，<br>到一个<span>项目。</span></h1><p class="hero-description">Jev 的开源项目、SDK、教程与评测。<br>发现一个思路，找到工具，开始动手。</p><form id="hero-search" class="hero-search" role="search" hidden><label class="sr-only" for="hero-q">搜索 Jev 项目与资源</label><span aria-hidden="true">⌕</span><input id="hero-q" type="search" placeholder="搜索工具、SDK 或使用场景…" autocomplete="off"><button type="submit" aria-label="搜索资源">→</button></form><div class="hero-actions"><a class="button primary" href="#resources">探索资源目录 <span>↗</span></a><a class="text-link" href="#learn">第一次了解 Jev？ <span>→</span></a></div><div class="hero-footnote"><span class="asterisk" aria-hidden="true">✳</span><p>围绕 TypeSafe System One 整理<br><span>社区维护 · 中英文入门</span></p></div></div>
<figure class="hero-art"><img src="assets/decision-paths.webp" alt="象牙色分岔轨道与橙色路径组成的决策装置概念插画" width="1672" height="941" fetchpriority="high"><figcaption><span>STUDY 01 / POSSIBLE PATHS</span><span>每一次选择，都通向新的可能 ↗</span></figcaption><div class="art-label" aria-hidden="true"><span>DECISION<br>IN MOTION</span><b>01—</b></div></figure>
</section>
__TOPIC_STRIP__
<section id="featured" class="featured shell" aria-labelledby="featured-title"><div class="section-heading"><div><p class="eyebrow">A FEW PLACES TO BEGIN</p><h2 id="featured-title">先看这几个。</h2><p class="featured-note">阅读入口，不是官方认证；链接指向原项目与 <a href="https://github.com/majiayu000/awesome-jev/blob/main/SOURCE.md">SOURCE.md</a>，本站未替你验证生产可用性。</p></div><a class="text-link" href="https://github.com/majiayu000/awesome-jev/blob/main/README_zh.md">查看全部入门精选 ↗</a></div>
<div class="featured-grid">
<article class="feature-card sdk-card"><div class="feature-visual" aria-hidden="true"><span class="code-tag">&lt;/&gt;</span><span class="visual-caption">THE BUILDING BLOCKS</span><span class="visual-index">01</span></div><div class="feature-body"><p class="eyebrow">OFFICIAL / SDK</p><h3>从官方客户端开始</h3><p>使用 JavaScript、TypeScript 或 Python，把 Jev 接入自己的程序。</p><div class="feature-links"><a href="https://github.com/typesafe-ai/typesafe-sdk-js">JavaScript ↗</a><a href="https://github.com/typesafe-ai/typesafe-sdk-python">Python ↗</a></div></div></article>
<article class="feature-card browser-card"><div class="feature-visual" aria-hidden="true"><span class="browser-glyph"><i></i><i></i><i></i><b>↗</b></span><span class="visual-caption">FROM CHOICE TO ACTION</span><span class="visual-index">02</span></div><div class="feature-body"><p class="eyebrow">BROWSER / AUTOMATION</p><h3>browser-use / jev-ultrafast</h3><p>看 Jev 怎样选操作与元素，请读原始实验。要用内置的 ultrafast 模式，请看 Browser Use 主项目。</p><div class="feature-links"><a href="https://github.com/browser-use/jev-ultrafast">原始实验 ↗</a><a href="https://github.com/browser-use/browser-use">内置模式 ↗</a></div></div></article>
<article class="feature-card router-card"><div class="feature-visual" aria-hidden="true"><span class="route-glyph"><i></i><i></i><i></i></span><span class="visual-caption">FIND THE RIGHT ROUTE</span><span class="visual-index">03</span></div><div class="feature-body"><p class="eyebrow">AGENTS / ROUTING</p><h3>jev-router</h3><p>为 Claude Code 和 Codex 的任务选择模型，需要 Jev 密钥与对应 CLI。</p><div class="feature-links"><a href="https://github.com/gargpratyush/jev-router">探索项目 ↗</a></div></div></article>
</div><p class="featured-review">2026-09-20 已核对首页四个仓库的状态与接入要求。<a href="https://github.com/majiayu000/awesome-jev/blob/main/guides/featured-review.md">查看核对记录与未验证部分 ↗</a></p></section>
<section id="resources" class="catalog-section" aria-labelledby="catalog-title"><div class="shell"><div class="section-heading"><div><p class="eyebrow">THE RESOURCE INDEX</p><h2 id="catalog-title">找到你需要的下一步。</h2></div><p class="section-caption">项目、工具、教程与文章<br>原始链接，按用途整理。</p></div>
<div class="catalog-main"><div id="filters" class="catalog-controls" hidden><label class="search-label" for="q"><span class="sr-only">搜索资源</span><span class="search-symbol" aria-hidden="true">⌕</span><input id="q" aria-describedby="search-help" aria-keyshortcuts="Control+/" type="search" placeholder="搜索名称、用途或链接…" autocomplete="off"><kbd aria-hidden="true">Ctrl+/</kbd></label><label class="mobile-category" for="category"><span class="sr-only">分类</span><select id="category"><option value="">全部分类</option>__CATEGORY_OPTIONS__</select></label><button id="reset" class="reset" type="button">重置 ↺</button></div><p id="search-help" class="search-help">支持中文与多关键词，例如：浏览器 DOM。</p><div class="catalog-status"><p id="status" role="status" aria-live="polite">全部资源</p><div class="catalog-actions"><button id="share" type="button" hidden>复制筛选链接 ↗</button><div class="view-switch" id="view-switch" role="group" aria-label="目录显示方式" hidden><button type="button" data-view="grid" aria-pressed="true">▦ 卡片</button><button type="button" data-view="list" aria-pressed="false">☰ 列表</button></div></div></div><p id="share-status" role="status" aria-live="polite"></p><input id="share-url" aria-label="当前筛选链接" readonly hidden><div class="category-buttons" id="category-buttons" role="group" aria-label="按类别筛选" hidden><button type="button" data-category="" aria-pressed="true">全部分类</button>__CATEGORY_BUTTONS__</div>
__CATEGORY_DIRECTORY__<noscript><p>下方可直接阅读全部资源。启用 JavaScript 后可搜索、分类和翻页。</p></noscript><div id="grid" class="resource-list" data-view="grid">__RESOURCE_CARDS__</div><div id="empty" class="empty-state" hidden><span aria-hidden="true">∅</span><h3>暂时没有找到。</h3><p>试试项目英文名、相关用途，或重置筛选。</p><button type="button" id="empty-reset">重新浏览全部资源 ↗</button></div><nav id="pagination" class="pagination" aria-label="资源分页" hidden><button type="button" id="page-prev">← 上一页</button><span id="page-status" aria-live="polite"></span><button type="button" id="page-next">下一页 →</button></nav><p class="catalog-footnote">部分项目补充了中文用途说明，原始描述保留供对照。<a href="https://github.com/majiayu000/awesome-jev/blob/main/catalog/FULL.md">在 GitHub 阅读完整目录 ↗</a></p></div></div></section>
<section id="learn" class="learning shell" aria-labelledby="learn-title"><figure class="learning-art"><img src="assets/evaluation-study.webp" alt="金属平衡杆、陶瓷阶梯与琥珀色校准块组成的评估概念插画" width="1672" height="941" loading="lazy"><figcaption>STUDY 02 / MEASURE, THEN DECIDE</figcaption></figure><div class="learning-copy"><p class="eyebrow">UNDERSTAND BEFORE YOU BUILD</p><h2 id="learn-title">先动手，<br>也要看清边界。</h2><p>Jev 可以选择选项、打分和判断条件。输出格式正确，并不意味着判断一定正确。</p><div class="reading-list"><a href="https://docs.typesafe.ai/"><span>01</span><div><h3>认识 Jev</h3><p>官方文档、接口说明与快速入门</p></div><b>↗</b></a><a href="https://github.com/majiayu000/awesome-jev/blob/main/examples/README.md#中文"><span>02</span><div><h3>试一个实际用途</h3><p>运行离线工单示例，再按需接入 API</p></div><b>↗</b></a><a href="https://github.com/majiayu000/awesome-jev/blob/main/taxonomy/critique-limits.md"><span>03</span><div><h3>记录结果，也记录错误</h3><p>能力局限、评测方法与使用注意事项</p></div><b>↗</b></a></div>
<h3>先运行一个离线工单示例</h3>
<p>克隆仓库后，在仓库根目录用 Python 3.10+ 运行：</p>
<pre><code>python3 examples/ticket_routing.py
python3 examples/ticket_routing.py --threshold 0.99</code></pre>
<p>第一条标明 <code>demo_fixture_not_a_model_result</code> 并建议 <code>billing</code>；第二条转为 <code>human_review</code>。这是人工编写的固定数据，不调用模型、不移动工单，也不能用来证明模型准确率。</p>
<h3>什么时候用 Jev，什么时候用代码？</h3>
<p>语义分类可以用 Choice，按量表评价用 Score，判断陈述用 Noul。确定性的计算和权限检查留在代码中；需要长篇生成时使用相应的生成模型。参见 <a href="https://docs.typesafe.ai/introduction">官方原语说明</a>与<a href="https://github.com/majiayu000/awesome-jev/blob/main/guides/start.md#中文">双语入门指南</a>。</p>
<h3>能直接照抄置信度阈值吗？</h3>
<p>示例阈值只用于演示。先用自己的标注数据衡量错误与转人工比例，再选择阈值；格式有效也不能保证语义正确。参见<a href="https://docs.typesafe.ai/confidence">官方置信度说明</a>。</p>
<p>继续这个任务：__NEXT_STEPS__。</p>
</div></section>
<section class="contribute shell"><span class="contribute-symbol" aria-hidden="true">✳</span><div><p class="eyebrow">A COLLECTION GROWS BY SHARING</p><h2>发现了值得一试的项目？</h2><p>补充链接、修正描述，或分享一次有记录的使用经验。</p></div><a class="button primary" href="https://github.com/majiayu000/awesome-jev/blob/main/CONTRIBUTING.md">参与整理 <span>↗</span></a></section>
</main>
<footer class="site-footer"><div class="shell footer-top"><a class="footer-wordmark" href="#">awesome jev<span>↗</span></a><p>为好奇心找到一个起点。<br><span>A field guide to Jev & System One.</span></p></div><div class="shell footer-bottom"><p>社区维护，与 TypeSafe 无隶属关系。<br>收录不代表已验证安全性、准确率或生产可用性。</p><nav aria-label="页脚导航"><a href="https://github.com/majiayu000/awesome-jev/blob/main/SOURCE.md">资料来源</a><a href="https://github.com/majiayu000/awesome-jev/blob/main/updates/README.md">社区动态</a><a href="https://github.com/majiayu000/awesome-jev/blob/main/LICENSE">许可</a><a href="#">返回顶部 ↑</a></nav></div></footer>
</body></html>
'''

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if the published HTML is stale')
    args = parser.parse_args()
    outputs = build()
    docs = ROOT / 'docs'
    extra = unexpected_category_pages((docs / 'categories').glob('*.html'), docs, outputs)
    if extra:
        # A category may have been retired, or this may be a hand-written page.
        # Never delete it automatically or claim that rebuilding removed it.
        paths = ', '.join('docs/' + name for name in extra)
        raise SystemExit('Unexpected category pages: ' + paths
                         + '. Review and remove or relocate these files before rebuilding.')
    if args.check:
        stale = [name for name, content in outputs.items() if not (docs / name).exists() or (docs / name).read_text(encoding='utf-8') != content]
        if stale:
            raise SystemExit('Website is stale: ' + ', '.join(stale) + '. Run python3 scripts/build_site.py.')
        print('Generated website and current catalog JSON are up to date.')
    else:
        for name, content in outputs.items():
            output = ROOT / 'docs' / name
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(content, encoding='utf-8')
        print(f'Generated {len(outputs)} site files, including the current catalog JSON.')
