
"""
36.py — Markdown TOC Generator & Linter
Features:
  - Scans a Markdown file, extracts headings (#..######) and builds a GitHub-style TOC
  - Lints: heading level jumps, duplicate anchors, missing blank line before headings
  - Optionally inserts/updates TOC between <!-- TOC START --> and <!-- TOC END -->
  - Reports statistics: heading counts per level, longest heading, duplicate titles
Usage:
  python 36.py lint README.md
  python 36.py toc README.md --write
"""
import argparse, re, json
from pathlib import Path

H_RX = re.compile(r'^(?P<hashes>#{1,6})\s+(?P<title>.+?)\s*#*\s*$')
ANCHOR_BAD = re.compile(r'[^a-z0-9 -]')
SPACE_RX = re.compile(r'\s+')

def slugify(title: str) -> str:
    s = title.strip().lower()
    s = ANCHOR_BAD.sub('', s)
    s = SPACE_RX.sub('-', s)
    return s

def extract_headings(lines):
    heads = []
    for i, line in enumerate(lines, start=1):
        m = H_RX.match(line)
        if m:
            level = len(m.group('hashes'))
            title = m.group('title').strip()
            anchor = slugify(title)
            heads.append({'line': i, 'level': level, 'title': title, 'anchor': anchor})
    return heads

def build_toc(heads):
    out = []
    for h in heads:
        indent = '  ' * (h['level'] - 1)
        out.append(f"{indent}- [{h['title']}](#{h['anchor']})")
    return "\n".join(out) + "\n"

def lint(lines, heads):
    issues = []
    prev_level = None
    anchors = {}
    prev_blank = True
    for i, line in enumerate(lines, start=1):
        m = H_RX.match(line)
        if m:
            level = len(m.group('hashes'))
            title = m.group('title').strip()
            if prev_level is not None and level > prev_level + 1:
                issues.append(f"Line {i}: heading level jumps from {prev_level} to {level}")
            if not prev_blank:
                issues.append(f"Line {i}: missing blank line before heading")
            prev_level = level
            prev_blank = False
            anc = slugify(title)
            anchors[anc] = anchors.get(anc, 0) + 1
        else:
            prev_blank = (line.strip() == '')
    dup_anc = [a for a, c in anchors.items() if c > 1]
    for a in dup_anc:
        issues.append(f"Duplicate anchor: {a}")
    stats = {
        'count': len(heads),
        'levels': {str(k): sum(1 for h in heads if h['level'] == k) for k in range(1, 7)},
        'longest_title': max((len(h['title']) for h in heads), default=0),
        'duplicate_titles': sorted(list({h['title'] for h in heads if sum(1 for x in heads if x['title']==h['title'])>1}))
    }
    return issues, stats

def insert_toc(text: str, toc: str) -> str:
    start = '<!-- TOC START -->'
    end = '<!-- TOC END -->'
    if start in text and end in text:
        before = text.split(start, 1)[0]
        after = text.split(end, 1)[1]
        return before + start + "\n" + toc + end + after
    else:
        return start + "\n" + toc + end + "\n\n" + text

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p_l = sub.add_parser('lint'); p_l.add_argument('md')
    p_t = sub.add_parser('toc'); p_t.add_argument('md'); p_t.add_argument('--write', action='store_true')

    args = ap.parse_args()
    text = Path(args.md).read_text(encoding='utf-8')
    lines = text.splitlines()
    heads = extract_headings(lines)

    if args.cmd == 'lint':
        issues, stats = lint(lines, heads)
        print(json.dumps({'issues': issues, 'stats': stats}, indent=2, ensure_ascii=False))
    else:
        toc = build_toc(heads)
        if args.write:
            new = insert_toc(text, toc)
            Path(args.md).write_text(new, encoding='utf-8')
            print("TOC written to file between markers.")
        else:
            print(toc)

if __name__ == '__main__':
    main()
