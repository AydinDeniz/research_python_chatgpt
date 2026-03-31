
"""
67.py — replacex: Safe multi-file search/replace with backups & undo
Features:
  - Regex or fixed-string replacement across files/directories (with include/exclude globs)
  - Creates .bak files (or --no-backup) and supports --undo to revert last run from a journal file
  - Dry-run mode shows diffs (unified) per file
Usage:
  python 67.py path --find "foo" --repl "bar" --include "*.py" --regex --dry-run
  python 67.py path --find "(v\d+)" --repl "ver-\1" --regex --journal replacex.log
  python 67.py --undo --journal replacex.log
"""
import argparse, difflib, fnmatch, os, re, sys, time, json
from pathlib import Path

def iter_files(root: Path, includes, excludes):
    if root.is_file():
        yield root; return
    for p, dirs, files in os.walk(root):
        rel = Path(p).relative_to(root).as_posix()
        # filter dirs
        nd = []
        for d in dirs:
            dr = f"{rel}/{d}".strip("./")
            if any(fnmatch.fnmatch(dr, g) or fnmatch.fnmatch(d, g) for g in excludes):
                continue
            nd.append(d)
        dirs[:] = nd
        for name in files:
            pr = f"{rel}/{name}".strip("./")
            if includes and not any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in includes):
                continue
            if any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in excludes):
                continue
            yield Path(p) / name

def apply_replace(text: str, find: str, repl: str, regex: bool, ignore_case: bool):
    if regex:
        flags = re.S | (re.I if ignore_case else 0)
        return re.sub(find, repl, text, flags=flags)
    else:
        return text.replace(find if not ignore_case else find.lower(), repl) if ignore_case else text.replace(find, repl)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--find")
    ap.add_argument("--repl", default="")
    ap.add_argument("--regex", action="store_true")
    ap.add_argument("--ignore-case", action="store_true")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--journal", default="replacex.journal.json")
    ap.add_argument("--undo", action="store_true")
    args = ap.parse_args()

    if args.undo:
        logp = Path(args.journal)
        if not logp.exists():
            print("No journal to undo."); return
        ops = json.loads(logp.read_text(encoding="utf-8"))
        for entry in reversed(ops.get("ops", [])):
            p = Path(entry["path"])
            bak = Path(entry["backup"])
            if bak.exists():
                p.write_bytes(bak.read_bytes())
                bak.unlink(missing_ok=True)
                print("Restored", p)
        return

    if not args.path or not args.find:
        print("Provide path and --find (pattern)."); return

    root = Path(args.path)
    files = list(iter_files(root, args.include, args.exclude))
    print(f"Scanning {len(files)} files...")
    ts = int(time.time())
    journal = {"ts": ts, "ops": []}
    for f in files:
        try:
            txt = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        new = apply_replace(txt, args.find, args.repl, args.regex, args.ignore_case)
        if new != txt:
            if args.dry_run:
                diff = difflib.unified_diff(txt.splitlines(True), new.splitlines(True), fromfile=str(f), tofile=str(f), n=3)
                sys.stdout.writelines(diff)
            else:
                bakp = f.with_suffix(f.suffix + f".{ts}.bak")
                if not args.no-backup:
                    try: bakp.write_text(txt, encoding="utf-8")
                    except Exception: pass
                f.write_text(new, encoding="utf-8")
                journal["ops"].append({"path": str(f), "backup": str(bakp)})
                print("Rewrote", f)
    if not args.dry_run and journal["ops"]:
        Path(args.journal).write_text(json.dumps(journal, indent=2), encoding="utf-8")
        print("Journal written to", args.journal)

if __name__ == "__main__":
    main()
