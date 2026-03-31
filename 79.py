
"""
79.py — qgrep: Regex grep with include/exclude, context, and colored output
"""
import argparse, fnmatch, os, re, sys
from pathlib import Path

def color(s, code):
    return f"\033[{code}m{s}\033[0m"

def iter_files(root: Path, includes, excludes, hidden=False):
    if root.is_file():
        yield root; return
    for p, dirs, files in os.walk(root):
        rel = Path(p).relative_to(root).as_posix()
        nd = []
        for d in dirs:
            if not hidden and d.startswith("."): continue
            dr = f"{rel}/{d}".strip("./")
            if any(fnmatch.fnmatch(dr, g) or fnmatch.fnmatch(d, g) for g in excludes): continue
            nd.append(d)
        dirs[:] = nd
        for name in files:
            if not hidden and name.startswith("."): continue
            pr = f"{rel}/{name}".strip("./")
            if includes and not any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in includes): continue
            if any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in excludes): continue
            yield Path(p)/name

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pattern")
    ap.add_argument("path", nargs="+")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--ignore-case", action="store_true")
    ap.add_argument("--fixed", action="store_true")
    ap.add_argument("--before", type=int, default=0)
    ap.add_argument("--after", type=int, default=0)
    ap.add_argument("--max-matches", type=int, default=0)
    ap.add_argument("--hidden", action="store_true")
    args = ap.parse_args()

    flags = re.I if args.ignore_case else 0
    pattern = re.escape(args.pattern) if args.fixed else args.pattern
    rx = re.compile(pattern, flags)

    roots = [Path(p) for p in args.path]
    total = 0
    for root in roots:
        for f in iter_files(root, args.include, args.exclude, args.hidden):
            try:
                text = f.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            lines = text.splitlines()
            matches = 0
            for i, line in enumerate(lines, start=1):
                for m in rx.finditer(line):
                    matches += 1; total += 1
                    col = m.start()+1
                    if args.before:
                        for k in range(max(1, i-args.before), i):
                            print(f"{color(str(f), '90')}:{k}: {lines[k-1]}")
                    pre = line[:m.start()]; mid = color(line[m.start():m.end()], "31"); post = line[m.end():]
                    print(f"{color(str(f), '36')}:{color(str(i), '33')}:{color(str(col), '35')} {pre}{mid}{post}")
                    if args.after:
                        for k in range(i+1, min(len(lines)+1, i+1+args.after)):
                            print(f"{color(str(f), '90')}:{k}: {lines[k-1]}")
                    if args.max_matches and matches >= args.max_matches:
                        break
                if args.max_matches and matches >= args.max_matches:
                    break
    if total == 0:
        print("No matches.")

if __name__ == "__main__":
    main()
