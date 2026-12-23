# ai coding: 将书单编译为零依赖静态站点并生成旧链接跳转 2026/12/23: 09:13
from datetime import date
from html import escape
import json
from pathlib import Path
import re
from shutil import copy2, copytree
from string import Template
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent
SITE = ROOT / 'dist'
LINK_ICON = ('<svg class="external-link-icon" viewBox="0 0 16 16" aria-hidden="true">'
             '<path d="M9 2h5v5M14 2 7 9m5 0v5H2V4h5"/></svg>')
INLINE = re.compile(r'<span class="hide_star">([^<]*)</span>|\[([^\]]+)\]\(((?:[^()\s]|\([^()\s]*\))+)\)')
YEAR = re.compile(r'(\d{4}) ‹[^›]*›')
LEGACY_PAGE = '''<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<title>书单</title>
<link rel="canonical" href="$home">
<script>
  const home = new URL(location.protocol === 'file:' ? '../index.html' : '../', location.href);
  home.search = location.search;
  home.hash = location.hash;
  location.replace(home.href);
</script>
<a href="../index.html">书单</a>
</html>
'''


# ai coding: 保持原站 Markdown 的引号、破折号和省略号排版 2026/12/23: 09:15
def render_text(text):
    text = text.replace('---', '—').replace('--', '–')
    text = re.sub(r"(^|[-—/(\[{\"\s])'", r'\1‘', text).replace("'", '’')
    text = re.sub(r'(^|[-—/(\[{‘\s])"', r'\1“', text).replace('"', '”')
    return escape(text.replace('...', '…'))


def render_inline(source, domain):
    def render_token(match):
        hidden, label, href = match.groups()
        if hidden is not None:
            return f'<span class="hide_star">{escape(hidden)}</span>'
        url = urlsplit(href)
        if url.scheme and url.scheme not in ('http', 'https'):
            return escape(match[0])
        external = url.hostname and url.hostname != domain
        attrs = ' class="link" target="_blank" rel="noopener"' if external else ''
        icon = LINK_ICON if external else ''
        return f'<a{attrs} href="{escape(href)}">{render_text(label)}{icon}</a>'

    # ai coding: 只对 Markdown 文本段转换标点 2026/12/23: 09:15
    parts = []
    end = 0
    for match in INLINE.finditer(source):
        parts.extend((render_text(source[end:match.start()]), render_token(match)))
        end = match.end()
    parts.append(render_text(source[end:]))
    return ''.join(parts)


def split_row(line):
    return [cell.strip().replace(r'\|', '|') for cell in re.split(r'(?<!\\)\|', line[1:-1])]


def render_table(lines, domain):
    header, delimiter, *rows = map(split_row, lines)
    if len(header) != 8 or len(delimiter) != len(header):
        raise ValueError('书单表格的表头和分隔行须各有 8 列')
    if any(not re.fullmatch(r':?-+:?', d) for d in delimiter):
        raise ValueError(f'书单表格的分隔行格式有误：{lines[1]}')
    aligns = ['center' if d.startswith(':') and d.endswith(':') else
              'left' if d.startswith(':') else 'right' if d.endswith(':') else ''
              for d in delimiter]

    def render_row(cells, tag):
        # 补齐省略的尾列，与原 Markdown 表格的解析行为一致。
        cells = (cells + [''] * len(header))[:len(header)]
        return '<tr>' + ''.join(
            f'<{tag}{f" align={align}" if align else ""}>{render_inline(cell, domain)}</{tag}>'
            for cell, align in zip(cells, aligns)
        ) + '</tr>'

    return ('<table>\n<thead>' + render_row(header, 'th') + '</thead>\n<tbody>\n' +
            '\n'.join(render_row(row, 'td') for row in rows) + '\n</tbody>\n</table>')


def render_booklist(source, domain):
    blocks = []
    for block in re.split(r'\n(?:[ \t]*\n)+', source.strip()):
        lines = [line.strip() for line in block.splitlines()]
        if lines[0].startswith('## '):
            title = lines.pop(0)[3:].strip()
            blocks.append(('heading', title))
        if lines:
            kind = ('table' if lines[0].startswith('|') else
                    'quote' if lines[0].startswith('>') else 'text')
            blocks.append((kind, lines))

    html = []
    for i, (kind, value) in enumerate(blocks):
        if kind == 'heading':
            title = value
            anchor = escape(title.replace(' ', '-'))
            if YEAR.fullmatch(title) and i + 1 < len(blocks) and blocks[i + 1][0] == 'table':
                count = len(blocks[i + 1][1]) - 2
                title = YEAR.sub(rf'\g<1> ‹{count:02d}›', title)
            html.append(f'<h2 id="{anchor}">{escape(title)}</h2>')
        elif kind == 'table':
            if len(value) < 2 or any(not line.endswith('|') for line in value):
                raise ValueError(f'书单表格须包含分隔行，每行须以 | 开头和结尾：{value[0]}')
            html.append(render_table(value, domain))
        elif kind == 'quote':
            # ai coding: 保留年度总结同段内的 Markdown 换行 2026/12/23: 09:16
            quote = '\n'.join(line[1:].strip() for line in value)
            paragraphs = [part for part in quote.split('\n\n') if part.strip()]
            rendered = ['<br>'.join(render_inline(line, domain) for line in p.splitlines())
                        for p in paragraphs]
            html.append('<blockquote>' + ''.join(f'<p>{p}</p>' for p in rendered) + '</blockquote>')
        else:
            html.append(f'<p>{render_inline(chr(10).join(value), domain)}</p>')
    return '\n'.join(html)


def build():
    _, frontmatter, source = (ROOT / 'Read.md').read_text(encoding='utf-8').split('---\n', 2)
    metadata = dict(re.findall(r'^(title|create|update):\s*(.+)$', frontmatter, re.M))
    config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
    domain = (ROOT / 'CNAME').read_text(encoding='utf-8').strip()
    home = f'https://{domain}/'
    page = Template((ROOT / 'src/template.html').read_text(encoding='utf-8')).substitute(
        title=escape(metadata['title']),
        create=date.fromisoformat(metadata['create'][:10]).isoformat(),
        update=date.fromisoformat(metadata['update'][:10]).isoformat(),
        years=f'{config["footer_since"]} - {date.today().year}',
        home=escape(home),
        content=render_booklist(source, domain),
        config=json.dumps(config, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c'),
    )
    (SITE / 'Read').mkdir(parents=True, exist_ok=True)
    (SITE / 'index.html').write_text(page, encoding='utf-8')
    (SITE / 'Read/index.html').write_text(Template(LEGACY_PAGE).substitute(home=escape(home)), encoding='utf-8')
    for filename in ('style.css', 'app.js', 'book-merge.js'):
        copy2(ROOT / 'src' / filename, SITE / filename)
    copytree(ROOT / 'assets', SITE / 'assets', dirs_exist_ok=True)
    copy2(ROOT / 'CNAME', SITE)
    (SITE / '.nojekyll').touch()


if __name__ == '__main__':
    build()
