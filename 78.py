
"""
78.py — dedup: Find duplicate files by hash; optionally delete or hardlink
"""
import argparse, fnmatch, hashlib, os
from pathlib import Path

def sha256(path: Path, chunk=1<<20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()

def iter_files(root: Path, includes, excludes):
    for p, dirs, files in os.walk(root):
        rel = Path(p).relative_to(root).as_posix()
        nd = []
        for d in dirs:
            dr = f"{rel}/{d}".strip("./")
            if any(fnmatch.fnmatch(dr, g) or fnmatch.fnmatch(d, g) for g in excludes): continue
            nd.append(d)
        dirs[:] = nd
        for name in files:
            pr = f"{rel}/{name}".strip("./")
            if includes and not any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in includes): continue
            if any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in excludes): continue
            yield Path(p)/name

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-bytes", type=int, default=1)
    ap.add_argument("--delete", action="store_true")
    ap.add_argument("--hardlink", action="store_true")
    args = ap.parse_args()
    root = Path(args.path)
    by_size = {}
    for f in iter_files(root, args.include, args.exclude):
        try:
            st = f.stat()
        except Exception:
            continue
        if st.st_size < args.min_bytes: 
            continue
        by_size.setdefault(st.st_size, []).append(f)
    groups = []
    for size, files in by_size.items():
        if len(files) < 2: continue
        by_hash = {}
        for f in files:
            try:
                h = sha256(f)
            except Exception:
                continue
            by_hash.setdefault(h, []).append(f)
        for h, fs in by_hash.items():
            if len(fs) > 1:
                groups.append(fs)
    saved = 0
    for grp in groups:
        print("DUPLICATES:")
        for f in grp:
            print("  ", f)
        keeper = grp[0]
        for f in grp[1:]:
            try:
                if args.delete:
                    size = f.stat().st_size
                    f.unlink()
                    saved += size
                    print("  deleted", f)
                elif args.hardlink:
                    f.unlink()
                    os.link(keeper, f)
                    print("  hardlinked", f, "->", keeper)
            except Exception as e:
                print("  error:", f, e)
    if args.delete:
        print(f"Estimated space saved: {saved} bytes")

if __name__ == "__main__":
    main()
