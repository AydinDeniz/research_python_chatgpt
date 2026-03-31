
"""
99.py — ssglite: Static site generator from Markdown (no deps)
Structure:
  content/   *.md (front matter optional at top: ---\nkey: value\n---)
  templates/ base.html, post.html, index.html
  output/    (generated)
Features:
  - Converts Markdown (subset) → HTML; builds index with newest first (by date in front matter or mtime)
  - Generates RSS feed (rss.xml); copies static assets from content/ (non-md files)
Usage:
  python 99.py build --root mysite
"""
import argparse, datetime, html, json, os, re, shutil, time
from pathlib import Path

# Simple Markdown to HTML (subset) reused here
H1 = re.compile(r'^(#{1,6})\s+(.*)$')
BOLD = re.compile(r'\*\*(.+?)\*\*')
IT = re.compile(r'\*(.+?)\*')
CODE = re.compile(r'`([^`]+)`')
LINK = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
IMG = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')

def md_inline(text):
    text = html.escape(text)
    text = IMG.sub(lambda m: f'<img alt="{html.escape(m.group(1))}" src="{html.escape(m.group(2))}">', text)
    text = LINK.sub(lambda m: f'<a href="{html.escape(m.group(2))}">{html.escape(m.group(1))}</a>', text)
    text = BOLD.sub(lambda m: f"<strong>{m.group(1)}</strong>", text)
    text = IT.sub(lambda m: f"<em>{m.group(1)}</em>", text)
    text = CODE.sub(lambda m: f"<code>{m.group(1)}</code>", text)
    return text

def parse_md(md: str):
    lines = md.splitlines()
    out = []; in_code=False; code_lang=""; para=[]
    def flush_para():
        nonlocal para
        if para:
            out.append(f"<p>{md_inline(' '.join(para))}</p>"); para=[]
    for ln in lines:
        if ln.startswith("```"):
            if in_code:
                out.append("</pre></code>"); in_code=False; code_lang=""
            else:
                flush_para(); in_code=True; code_lang=ln.strip("`").strip(); out.append(f'<code class="{code_lang}"><pre>')
            continue
        if in_code:
            out.append(html.escape(ln)); continue
        m = H1.match(ln)
        if m:
            flush_para()
            level = len(m.group(1)); text = m.group(2).strip()
            out.append(f"<h{level}>{md_inline(text)}</h{level}>"); continue
        if ln.strip() == "":
            flush_para(); continue
        out.append(md_inline(ln))
    flush_para()
    return "\n".join(out)

def fm_parse(text):
    # front matter between leading --- lines
    if not text.startswith("---\n"): return {}, text
    end = text.find("\n---\n", 4)
    if end == -1: return {}, text
    block = text[4:end]
    body = text[end+5:]
    meta = {}
    for ln in block.splitlines():
        if ":" in ln:
            k, v = ln.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, body

def load_posts(content_dir):
    posts = []
    for p in Path(content_dir).glob("*.md"):
        raw = p.read_text(encoding="utf-8")
        meta, body = fm_parse(raw)
        html_body = parse_md(body)
        title = meta.get("title") or p.stem
        date = meta.get("date")
        if not date:
            date = datetime.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d")
        slug = meta.get("slug") or p.stem
        posts.append({"title": title, "date": date, "slug": slug, "html": html_body, "meta": meta, "src": str(p)})
    posts.sort(key=lambda x: x["date"], reverse=True)
    return posts

def render(tpl, **ctx):
    text = Path(tpl).read_text(encoding="utf-8")
    for k, v in ctx.items():
        text = text.replace("{{"+k+"}}", v)
    return text

def build(root):
    content = Path(root)/"content"
    templates = Path(root)/"templates"
    out = Path(root)/"output"
    out.mkdir(parents=True, exist_ok=True)
    posts = load_posts(content)
    # copy static assets
    for p in content.iterdir():
        if p.suffix.lower() != ".md":
            dst = out/p.name
            if p.is_dir():
                if dst.exists(): shutil.rmtree(dst)
                shutil.copytree(p, dst)
            else:
                shutil.copy2(p, dst)
    # render posts
    for post in posts:
        html_text = render(templates/"post.html", title=post["title"], content=post["html"], date=post["date"])
        (out/f"{post['slug']}.html").write_text(html_text, encoding="utf-8")
    # render index
    items = []
    for post in posts[:20]:
        items.append(f'<li><a href="{post["slug"]}.html">{html.escape(post["title"])}</a> <small>{post["date"]}</small></li>')
    index_html = render(templates/"index.html", items="\n".join(items), title="Home")
    (out/"index.html").write_text(index_html, encoding="utf-8")
    # RSS
    rss_items = []
    now = time.strftime("%a, %d %b %Y %H:%M:%S +0000", time.gmtime())
    for post in posts[:20]:
        rss_items.append(f"<item><title>{html.escape(post['title'])}</title><link>{post['slug']}.html</link><pubDate>{post['date']}</pubDate></item>")
    rss = f'<?xml version="1.0"?><rss version="2.0"><channel><title>{html.escape(Path(root).name)}</title><lastBuildDate>{now}</lastBuildDate>{"".join(rss_items)}</channel></rss>'
    (out/"rss.xml").write_text(rss, encoding="utf-8")
    print(f"Built {len(posts)} post(s) → {out}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    if args.cmd == "build":
        build(args.root)

if __name__ == "__main__":
    main()
