
"""
39.py — Recursive Grep with Include/Exclude Globs and Context
Features:
  - Search text recursively in directory (or a single file)
  - Include/Exclude patterns (e.g., --include "*.py" --exclude ".git/*")
  - Case-insensitive, regex or fixed-string; before/after context
  - Prints results with file:line and context separators like grep
Usage:
  python 39.py "todo" src/ --include "*.py" --ignore ".git/*" -C 2
  python 39.py -E "\bdef\b" myfile.py -n
"""
import argparse, fnmatch, os, re
from pathlib import Path

def iter_files(root: Path, includes, ignores):
    if root.is_file():
        yield root; return
    for p, dirs, files in os.walk(root):
        rel_dir = os.path.relpath(p, root)
        # apply directory ignores
        new_dirs = []
        for d in dirs:
            rel = os.path.normpath(os.path.join(rel_dir, d)).replace('\\','/')
            if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(d, g) for g in ignores):
                continue
            new_dirs.append(d)
        dirs[:] = new_dirs
        for name in files:
            rel = os.path.normpath(os.path.join(rel_dir, name)).replace('\\','/')
            if includes and not any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g) for g in includes):
                continue
            if any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g) for g in ignores):
                continue
            yield Path(p) / name

def grep_file(path: Path, pattern, regex, ignore_case, before, after, number):
    try:
        lines = path.read_text(encoding='utf-8', errors='ignore').splitlines()
    except Exception:
        return []
    hits = []
    if not regex:
        if ignore_case:
            pattern_l = pattern.lower()
            match = lambda s: pattern_l in s.lower()
        else:
            match = lambda s: pattern in s
    else:
        flags = re.IGNORECASE if ignore_case else 0
        rx = re.compile(pattern, flags)
        match = lambda s: rx.search(s) is not None
    last_hit = -10**9
    for i, line in enumerate(lines, start=1):
        if match(line):
            start = max(1, i-before)
            end = min(len(lines), i+after)
            if start <= last_hit:
                # extend previous block
                hits[-1]['end'] = max(hits[-1]['end'], end)
            else:
                hits.append({'start': start, 'end': end})
            last_hit = end
    # render
    out = []
    for block in hits:
        for j in range(block['start'], block['end']+1):
            prefix = f"{path}:{j}:" if number else f"{path}:"
            out.append(prefix + lines[j-1])
        out.append("--")
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pattern')
    ap.add_argument('path', default='.', nargs='?')
    ap.add_argument('--include', action='append', default=[])
    ap.add_argument('--ignore', action='append', default=[])
    ap.add_argument('-i','--ignore-case', action='store_true')
    ap.add_argument('-E','--regex', action='store_true')
    ap.add_argument('-C', type=int, default=0, help='context lines (both before/after)')
    ap.add_argument('-n','--line-number', action='store_true')
    args = ap.parse_args()

    root = Path(args.path)
    files = iter_files(root, args.include, args.ignore)
    before = after = max(0, args.C)
    for f in files:
        for line in grep_file(f, args.pattern, args.regex, args.ignore_case, before, after, args.line_number):
            print(line)

if __name__ == '__main__':
    main()
