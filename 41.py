
"""
41.py — Mini Static Site Builder (Markdown → HTML) with template & sitemap
Features:
  - Converts .md files in a content directory to .html under an output dir
  - Very small Markdown: headings, paragraphs, code blocks (```), inline `code`, bold **text**, italics *text*, links [t](u)
  - Generates a site-wide navigation (from folder structure) and sitemap.xml
  - Template support with {{ title }} and {{ content }} placeholders
Usage:
  python 41.py build content/ out/ --template template.html --site "My Site"
"""
import argparse, html, os, re, time
from pathlib import Path

H1 = re.compile(r'^# (.+)$')
HN = re.compile(r'^(#{2,6}) (.+)$')
BOLD = re.compile(r'\*\*(.+?)\*\*')
IT = re.compile(r'\*(.+?)\*')
CODE_INLINE = re.compile(r'`([^`]+)`')
LINK = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')

def md_to_html(md: str) -> tuple[str,str]:
    """Return (html, title)."""
    lines = md.splitlines()
    out = []
    title = "Untitled"
    in_code = False
    code_lang = ""
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            if not in_code:
                in_code = True; code_lang = line.strip().strip("`").strip()
                out.append(f"<pre><code class=\"lang-{html.escape(code_lang)}\">")
            else:
                out.append("</code></pre>")
                in_code = False
            continue
        if in_code:
            out.append(html.escape(line))
            continue
        m1 = H1.match(line)
        if m1 and i == 0:
            title = m1.group(1).strip()
            out.append(f"<h1>{html.escape(title)}</h1>"); continue
        m2 = HN.match(line)
        if m2:
            lvl = len(m2.group(1)); txt = m2.group(2)
            out.append(f"<h{lvl}>{inline(txt)}</h{lvl}>"); continue
        if line.strip() == "":
            out.append("")
        else:
            out.append(f"<p>{inline(line)}</p>")
    return "\n".join(out), title

def inline(text: str) -> str:
    t = html.escape(text)
    t = BOLD.sub(lambda m: f"<strong>{html.escape(m.group(1))}</strong>", t)
    t = IT.sub(lambda m: f"<em>{html.escape(m.group(1))}</em>", t)
    t = CODE_INLINE.sub(lambda m: f"<code>{html.escape(m.group(1))}</code>", t)
    t = LINK.sub(lambda m: f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1))}</a>', t)
    return t

def build(content_dir: Path, out_dir: Path, template: Path|None, site: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    tpl = "<!doctype html><meta charset='utf-8'><title>{{ title }} – {{ site }}</title><body><main>{{ content }}</main></body>"
    if template and template.exists():
        tpl = template.read_text(encoding="utf-8")
    pages = []
    for root, _, files in os.walk(content_dir):
        for name in files:
            if not name.lower().endswith(".md"): 
                continue
            src = Path(root) / name
            rel = src.relative_to(content_dir).with_suffix(".html")
            dst = out_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            html_body, title = md_to_html(src.read_text(encoding="utf-8"))
            page = tpl.replace("{{ title }}", html.escape(title)).replace("{{ site }}", html.escape(site)).replace("{{ content }}", html_body)
            dst.write_text(page, encoding="utf-8")
            pages.append((str(rel).replace("\\","/"), title, time.strftime("%Y-%m-%d")))
    # sitemap
    sm = ["<?xml version=\"1.0\" encoding=\"UTF-8\"?>","<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">"]
    for rel, _, _ in pages:
        sm.append(f"  <url><loc>/{rel}</loc></url>")
    sm.append("</urlset>")
    (out_dir / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
    # nav
    nav = ["<ul>"] + [f'<li><a href="/{rel}">{html.escape(title)}</a></li>' for rel, title, _ in pages] + ["</ul>"]
    (out_dir / "nav.html").write_text("\n".join(nav), encoding="utf-8")
    print(f"Built {len(pages)} pages to {out_dir}")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build")
    p.add_argument("content")
    p.add_argument("out")
    p.add_argument("--template")
    p.add_argument("--site", default="Site")
    args = ap.parse_args()
    if args.cmd == "build":
        build(Path(args.content), Path(args.out), Path(args.template) if args.template else None, args.site)

if __name__ == "__main__":
    main()
