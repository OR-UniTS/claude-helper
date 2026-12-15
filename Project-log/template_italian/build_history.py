#!/usr/bin/env python3
"""Generate history_md.js and HISTORY.html from HISTORY.md (same folder). Standard library only.

  python3 build_history.py

- history_md.js: window.HISTORY_MD = { id: html }, one entry per section '## H<n>. ...' or '### H<n><letter>. ...'
  (the body of the section, without its heading), shown by history_tree.html under "Mostra dettagli".
- HISTORY.html: the whole HISTORY.md formatted, one anchor per section (HISTORY.html#H4c), same light/dark theme as the
  tree, link back to history_tree.html.
Run it again after every change to HISTORY.md. The Markdown converter covers what the log uses: headings, paragraphs,
nested lists with continuation lines, tables, bold, italic, code, links, horizontal rules.
"""
import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANG = 'it'
TEXT = {'back': '← albero', 'theme': 'tema ◐', 'title': 'History'}

SEC_RE = re.compile(r'^(#{2,3})\s+(H\d+[a-z]?)\.\s')
HEAD_RE = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
ITEM_RE = re.compile(r'^([-*+]|\d+[.)])\s+(.*)$')
HR_RE = re.compile(r'^\s*(-{3,}|\*{3,}|_{3,})\s*$')


# ---------------------------------------------------------------- inline

def inline(s):
    codes = []

    def keep(m):
        codes.append('<code>' + html.escape(m.group(2), quote=False) + '</code>')
        return f'\x00{len(codes) - 1}\x00'

    s = re.sub(r'(`+)(.+?)\1', keep, s)
    s = html.escape(s, quote=False)
    s = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)',
               lambda m: f'<a href="{m.group(2).replace(chr(34), "%22")}">{m.group(1)}</a>', s)
    s = re.sub(r'\*\*(?=\S)(.+?)(?<=\S)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'__(?=\S)(.+?)(?<=\S)__(?!\w)', r'<b>\1</b>', s)
    s = re.sub(r'(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])', r'<i>\1</i>', s)
    s = re.sub(r'(?<![\w_])_(?![\s_])(.+?)(?<![\s_])_(?![\w_])', r'<i>\1</i>', s)
    return re.sub(r'\x00(\d+)\x00', lambda m: codes[int(m.group(1))], s)


# ---------------------------------------------------------------- blocks

def indent(line):
    return len(line) - len(line.lstrip(' '))


def is_table(line):
    return line.lstrip().startswith('|')


def is_block_start(line):
    t = line.strip()
    return bool(HEAD_RE.match(t) or HR_RE.match(t) or is_table(t) or ITEM_RE.match(t))


def cells(line):
    t = line.strip()
    if t.startswith('|'):
        t = t[1:]
    if t.endswith('|'):
        t = t[:-1]
    return [c.strip() for c in t.split('|')]


def table(lines):
    rows = [cells(l) for l in lines]
    align = []
    if len(rows) > 1 and all(re.fullmatch(r':?-+:?', c) for c in rows[1] if c):
        for c in rows[1]:
            align.append('center' if c.startswith(':') and c.endswith(':') else 'right' if c.endswith(':') else '')
        head, body = rows[0], rows[2:]
    else:
        head, body = None, rows

    def tr(row, tag):
        out = []
        for i, c in enumerate(row):
            a = align[i] if i < len(align) else ''
            style = f' style="text-align:{a}"' if a else ''
            out.append(f'<{tag}{style}>{inline(c)}</{tag}>')
        return '<tr>' + ''.join(out) + '</tr>'

    out = '<table>'
    if head is not None:
        out += '<thead>' + tr(head, 'th') + '</thead>'
    return out + '<tbody>' + ''.join(tr(r, 'td') for r in body) + '</tbody></table>'


def blocks(lines, tight=False, anchors=False):
    """Convert a list of lines (already de-indented) to HTML."""
    out, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i]
        t = line.strip()
        if not t:
            i += 1
            continue
        m = HEAD_RE.match(t)
        if m and indent(line) < 4:
            level, text = len(m.group(1)), m.group(2)
            sec = SEC_RE.match(t)
            ida = f' id="{sec.group(2)}"' if anchors and sec else ''
            out.append(f'<h{level}{ida}>{inline(text)}</h{level}>')
            i += 1
            continue
        if HR_RE.match(t):
            out.append('<hr>')
            i += 1
            continue
        if is_table(t):
            j = i
            while j < n and is_table(lines[j]):
                j += 1
            out.append(table(lines[i:j]))
            i = j
            continue
        m = ITEM_RE.match(t)
        if m:
            html_list, i = list_block(lines, i)
            out.append(html_list)
            continue
        j = i + 1
        while j < n and lines[j].strip() and not is_block_start(lines[j]):
            j += 1
        text = inline(' '.join(l.strip() for l in lines[i:j]))
        out.append(text if tight else f'<p>{text}</p>')
        i = j
    return '\n'.join(out)


def list_block(lines, i):
    """A list starting at lines[i] (indent 0); returns (html, next index)."""
    n = len(lines)
    first = ITEM_RE.match(lines[i].strip())
    ordered = first.group(1)[0].isdigit()
    items = []
    while i < n:
        k = i
        while k < n and not lines[k].strip():
            k += 1  # blank lines between two items of the same list
        if k < n and k > i and ITEM_RE.match(lines[k]) and indent(lines[k]) == 0:
            i = k
        m = ITEM_RE.match(lines[i]) if indent(lines[i]) == 0 else None
        if not m or m.group(1)[0].isdigit() != ordered:
            break
        width = len(lines[i]) - len(m.group(2)) if m.group(2) else len(m.group(1)) + 1
        body = [m.group(2)]
        j, loose = i + 1, False
        while j < n:
            l = lines[j]
            if not l.strip():
                k = j
                while k < n and not lines[k].strip():
                    k += 1
                if k < n and indent(lines[k]) > 0:
                    body.extend([''] * (k - j))
                    loose = True
                    j = k
                    continue
                break
            if indent(l) > 0:
                body.append(l[min(width, indent(l)):])
            elif not is_block_start(l) and body[-1].strip():
                body.append(l)  # lazy continuation
            else:
                break
            j += 1
        tight = not loose and not any(is_table(b) for b in body)
        items.append(f'<li>{blocks(body, tight=tight)}</li>')
        i = j
    tag = 'ol' if ordered else 'ul'
    start = ''
    if ordered:
        num = int(re.match(r'\d+', first.group(1)).group())
        start = f' start="{num}"' if num != 1 else ''
    return f'<{tag}{start}>' + ''.join(items) + f'</{tag}>', i


# ---------------------------------------------------------------- files

def read_history():
    text = (HERE / 'HISTORY.md').read_text(encoding='utf-8')
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    return text.split('\n')


def sections(lines):
    """{id: body lines} for every '## H<n>' / '### H<n><letter>' heading, up to the next heading."""
    out, cur = {}, None
    for line in lines:
        m = SEC_RE.match(line)
        if m:
            cur = m.group(2)
            out[cur] = []
        elif HEAD_RE.match(line) and indent(line) < 4:
            cur = None
        elif cur:
            out[cur].append(line)
    return out


PAGE = '''<!doctype html>
<!-- Generated by build_history.py from HISTORY.md: do not edit, run build_history.py again. -->
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ --bg: #f7f6f2; --surface: #ffffff; --ink: #1f2328; --ink-2: #57606a; --line: #d0d7de; --link: #0969da; }}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{ --bg: #0d1117; --surface: #161b22; --ink: #e6edf3; --ink-2: #9198a1; --line: #30363d; --link: #58a6ff; }}
}}
:root[data-theme="dark"] {{ --bg: #0d1117; --surface: #161b22; --ink: #e6edf3; --ink-2: #9198a1; --line: #30363d; --link: #58a6ff; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--ink); font: 15px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; }}
nav {{ max-width: 900px; margin: 0 auto; padding: 16px 16px 0; display: flex; justify-content: space-between; font-size: 13px; }}
nav a, nav button {{ color: var(--ink-2); text-decoration: none; background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }}
main {{ max-width: 900px; margin: 0 auto; padding: 8px 16px 64px; }}
a {{ color: var(--link); }}
h1 {{ font-size: 24px; }}
h2 {{ font-size: 19px; margin-top: 32px; padding-top: 8px; border-top: 1px solid var(--line); }}
h3 {{ font-size: 16px; margin-top: 22px; }}
h2:target, h3:target {{ background: var(--surface); outline: 2px solid var(--link); outline-offset: 4px; border-radius: 4px; }}
hr {{ border: 0; border-top: 1px solid var(--line); margin: 24px 0; }}
hr + h2 {{ border-top: 0; padding-top: 0; }}
ul, ol {{ padding-left: 1.4em; }}
li {{ margin: 2px 0; }}
li > p {{ margin: 4px 0; }}
table {{ border-collapse: collapse; font-size: 13px; margin: 8px 0; display: block; overflow-x: auto; }}
th, td {{ border: 1px solid var(--line); padding: 3px 8px; text-align: left; }}
th {{ background: var(--surface); }}
code {{ font-size: 13px; background: var(--surface); border: 1px solid var(--line); padding: 0 4px; border-radius: 4px; }}
</style>
</head>
<body>
<nav><a href="history_tree.html">{back}</a><button id="theme">{theme}</button></nav>
<main>
{body}
</main>
<script>
const root = document.documentElement;
try {{ const t = localStorage.getItem('theme'); if (t) root.dataset.theme = t; }} catch (e) {{}}
document.getElementById('theme').onclick = () => {{
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  root.dataset.theme = dark ? 'light' : 'dark';
  try {{ localStorage.setItem('theme', root.dataset.theme); }} catch (e) {{}}
}};
</script>
</body>
</html>
'''


def main():
    lines = read_history()
    secs = {k: blocks(v) for k, v in sections(lines).items()}
    js = ('// Generated by build_history.py from HISTORY.md: do not edit, run build_history.py again.\n'
          '// One entry per section of HISTORY.md (same id as the nodes of history_data.js), already in HTML.\n'
          'window.HISTORY_MD = ' + json.dumps(secs, ensure_ascii=False, indent=1) + ';\n')
    (HERE / 'history_md.js').write_text(js, encoding='utf-8')
    page = PAGE.format(lang=LANG, body=blocks(lines, anchors=True), **TEXT)
    (HERE / 'HISTORY.html').write_text(page, encoding='utf-8')
    print(f'history_md.js: {len(secs)} sections; HISTORY.html written')


if __name__ == '__main__':
    main()
