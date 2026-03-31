
    """
    7.py — Minimal Markdown→HTML converter with Table of Contents (TOC).
    Features:
      - Headings (# .. ######) with ids
      - Fenced code blocks ```lang (no highlighting) and inline `code`
      - Paragraphs, blank-line separation
      - Unordered lists (-, *, +) with nesting up to 3 levels
      - Emphasis: **bold**, *italic*, ~~strike~~
      - Links: [text](url)
      - Auto-generated TOC based on headings (H1..H6)
    Usage:
      python 7.py input.md -o output.html --title "Doc Title" --toc
    Limitations: This is a small, dependency-free subset (not CommonMark-complete).
    """
    import re, html, argparse, sys
    from typing import List, Tuple

    H_RE = re.compile(r'^(#{1,6})\s+(.*)$')
    UL_RE = re.compile(r'^(\s*)([-*+])\s+(.*)$')
    FENCE_RE = re.compile(r'^```(\w+)?\s*$')
    LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
    BOLD_RE = re.compile(r'\*\*([^*]+)\*\*')
    ITALIC_RE = re.compile(r'\*([^*]+)\*')
    STRIKE_RE = re.compile(r'~~([^~]+)~~')
    INLINE_CODE_RE = re.compile(r'`([^`]+)`')

    def slugify(text: str) -> str:
        s = re.sub(r'[^a-zA-Z0-9\s-]', '', text).strip().lower()
        s = re.sub(r'\s+', '-', s)
        return s[:64] or 'h'

    def render_inline(text: str) -> str:
        text = html.escape(text, quote=False)
        # Unescape link labels later; process links last
        text = STRIKE_RE.sub(lambda m: f"<del>{m.group(1)}</del>", text)
        text = BOLD_RE.sub(lambda m: f"<strong>{m.group(1)}</strong>", text)
        text = ITALIC_RE.sub(lambda m: f"<em>{m.group(1)}</em>", text)
        text = INLINE_CODE_RE.sub(lambda m: f"<code>{m.group(1)}</code>", text)
        text = LINK_RE.sub(lambda m: f'<a href="{html.escape(m.group(2), quote=True)}">{m.group(1)}</a>', text)
        return text

    def parse(md: str) -> Tuple[str, List[Tuple[int,str,str]]]:
        lines = md.splitlines()
        html_out: List[str] = []
        toc: List[Tuple[int,str,str]] = []  # (level, text, id)

        in_code = False
        code_lang = ""
        code_buf: List[str] = []
        list_stack: List[int] = []  # indentation levels

        def close_lists(to_level=0):
            nonlocal list_stack, html_out
            while len(list_stack) > to_level:
                html_out.append("</ul>")
                list_stack.pop()

        i = 0
        while i < len(lines):
            line = lines[i]

            # Code fences
            m = FENCE_RE.match(line)
            if m:
                if in_code:
                    # close block
                    code_html = html.escape("\n".join(code_buf))
                    class_attr = f' class="language-{code_lang}"' if code_lang else ""
                    html_out.append(f"<pre><code{class_attr}>{code_html}</code></pre>")
                    code_buf.clear()
                    in_code = False
                    code_lang = ""
                else:
                    in_code = True
                    code_lang = (m.group(1) or "").lower()
                i += 1
                continue
            if in_code:
                code_buf.append(line)
                i += 1
                continue

            # Headings
            hm = H_RE.match(line)
            if hm:
                close_lists(0)
                level = len(hm.group(1))
                text = hm.group(2).strip()
                hid = slugify(text)
                # Ensure uniqueness if repeated
                dup = 1
                orig = hid
                while any(hid == t[2] for t in toc):
                    dup += 1
                    hid = f"{orig}-{dup}"
                toc.append((level, text, hid))
                html_out.append(f'<h{level} id="{hid}">{render_inline(text)}</h{level}>')
                i += 1
                continue

            # Unordered lists
            um = UL_RE.match(line)
            if um:
                spaces = len(um.group(1).replace("\t", "    "))
                level = min(spaces // 2, 2)  # nest up to 3 levels
                while len(list_stack) < level + 1:
                    html_out.append("<ul>")
                    list_stack.append(level)
                while len(list_stack) > level + 1:
                    html_out.append("</ul>")
                    list_stack.pop()
                html_out.append(f"<li>{render_inline(um.group(3).strip())}</li>")
                i += 1
                continue

            # Paragraph / blank
            if line.strip() == "":
                close_lists(0)
                html_out.append("")
            else:
                close_lists(0)
                html_out.append(f"<p>{render_inline(line.strip())}</p>")
            i += 1

        close_lists(0)
        return "\n".join(html_out), toc

    def build_html(body: str, toc: List[Tuple[int,str,str]], title: str, include_toc: bool) -> str:
        toc_html = ""
        if include_toc and toc:
            parts = ["<nav class=\"toc\"><h2>Contents</h2><ul>"]
            prev_level = toc[0][0]
            stack = 1
            for level, text, hid in toc:
                while level > prev_level:
                    parts.append("<ul>")
                    prev_level += 1
                    stack += 1
                while level < prev_level and stack > 0:
                    parts.append("</ul>")
                    prev_level -= 1
                    stack -= 1
                parts.append(f'<li><a href="#{hid}">{html.escape(text)}</a></li>')
            while stack > 0:
                parts.append("</ul>")
                stack -= 1
            parts.append("</nav>")
            toc_html = "\n".join(parts)
        return f"""<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,Ubuntu,Arial,sans-serif;line-height:1.6;max-width:900px;margin:2rem auto;padding:0 1rem}}
pre{{background:#f6f8fa;padding:1rem;overflow:auto;border-radius:8px}}
code{{font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace}}
.toc{{background:#f9fafb;border:1px solid #eee;border-radius:8px;padding:1rem;margin:1rem 0}}
.toc ul{{margin:0 0 0 1rem;padding:0}}
h1,h2,h3,h4,h5,h6{{scroll-margin-top:80px}}
a{{text-decoration:none}}
a:hover{{text-decoration:underline}}
</style>
<body>
{toc_html}
{body}
</body>
</html>"""

    def main():
        ap = argparse.ArgumentParser()
        ap.add_argument("input", nargs="?", help="Markdown file (or stdin)")
        ap.add_argument("-o","--output", required=True, help="Output HTML path")
        ap.add_argument("--title", default="Document", help="HTML <title>")
        ap.add_argument("--toc", action="store_true", help="Include table of contents")
        args = ap.parse_args()

        text = ""
        if args.input:
            with open(args.input, "r", encoding="utf-8") as f:
                text = f.read()
        else:
            if sys.stdin.isatty():
                print("Reading Markdown from stdin... (Ctrl-D to finish)")
            text = sys.stdin.read()

        body, toc = parse(text)
        html_doc = build_html(body, toc, args.title, args.toc)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(html_doc)
        print(f"Wrote {args.output} with {len(toc)} headings in TOC.")

    if __name__ == "__main__":
        main()
