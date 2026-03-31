
"""
83.py — md2html: Minimal Markdown→HTML with TOC, code blocks, and anchors
Supported:
  - #, ##, ### headings (IDs auto-generated), **bold**, *italic*, `inline code`
  - ``` fenced code blocks; links [text](url); images ![alt](src)
  - Table of contents (--toc) injected at top
Usage:
  python 83.py README.md --out README.html --title "Project"
"""
import argparse, html, re
from pathlib import Path

H1 = re.compile(r'^(#{1,3})\s+(.*)$')
BOLD = re.compile(r'\*\*(.+?)\*\*')
IT = re.compile(r'\*(.+?)\*')
CODE = re.compile(r'`([^`]+)`')
LINK = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
IMG = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')

def slug(s):
    return re.sub(r'[^a-z0-9]+','-', s.lower()).strip('-')

def parse(md: str):
    lines = md.splitlines()
    html_lines = []
    toc = []
    in_code = False
    code_lang = ""
    para = []
    def flush_para():
        nonlocal para
        if para:
            html_lines.append(f"<p>{inline(' '.join(para))}</p>")
            para = []
    def inline(text):
        text = html.escape(text)
        text = IMG.sub(lambda m: f'<img alt="{html.escape(m.group(1))}" src="{html.escape(m.group(2))}">', text)
        text = LINK.sub(lambda m: f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1))}</a>', text)
        text = BOLD.sub(lambda m: f"<strong>{m.group(1)}</strong>", text)
        text = IT.sub(lambda m: f"<em>{m.group(1)}</em>", text)
        text = CODE.sub(lambda m: f"<code>{m.group(1)}</code>", text)
        return text
    for ln in lines:
        if ln.startswith("```"):
            if in_code:
                html_lines.append("</pre></code>"); in_code=False; code_lang=""
            else:
                flush_para(); in_code=True; code_lang=ln.strip("`").strip(); html_lines.append(f'<code class="{code_lang}"><pre>')
            continue
        if in_code:
            html_lines.append(html.escape(ln)); continue
        m = H1.match(ln)
        if m:
            flush_para()
            level = len(m.group(1)); text = m.group(2).strip()
            ident = slug(text)
            toc.append((level, text, ident))
            html_lines.append(f'<h{level} id="{ident}">{inline(text)}</h{level}>')
            continue
        if ln.strip() == "":
            flush_para(); continue
        para.append(ln)
    flush_para()
    return html_lines, toc

def build_html(body_lines, toc, title):
    parts = ['<!DOCTYPE html>','<meta charset="utf-8">', f"<title>{html.escape(title or 'Document')}</title>", "<body>"]
    if toc:
        parts.append('<nav id="toc"><strong>Table of Contents</strong><ul>')
        for lvl, text, ident in toc:
            parts.append(f'<li style="margin-left:{(lvl-1)*12}px"><a href="#{ident}">{html.escape(text)}</a></li>')
        parts.append("</ul></nav><hr>")
    parts.extend(body_lines); parts.append("</body>")
    return "\n".join(parts)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title")
    ap.add_argument("--toc", action="store_true")
    args = ap.parse_args()
    md = Path(args.md).read_text(encoding="utf-8")
    body, toc = parse(md)
    html_doc = build_html(body, toc if args.toc else [], args.title)
    Path(args.out).write_text(html_doc, encoding="utf-8")
    print(f"Wrote {args.out}")

if __name__ == "__main__":
    main()
