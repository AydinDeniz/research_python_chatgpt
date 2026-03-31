
"""
40.py — Duplicate File Finder & Deduper
Features:
  - Scans directory recursively; groups files by size then SHA-256 hash
  - Prints duplicate sets with total reclaimable bytes
  - Optional actions: --delete (keep one), --hardlink (dedupe by replacing with hardlinks)
  - Exclude globs and minimum size threshold
Usage:
  python 40.py scan /path --min-bytes 1_000 --ignore ".git/*" --hardlink
"""
import argparse, fnmatch, hashlib, os
from pathlib import Path

def iter_files(root: Path, ignores, min_bytes: int):
    for p, _, files in os.walk(root):
        for name in files:
            full = Path(p) / name
            rel = full.relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(name, g) for g in ignores):
                continue
            try:
                st = full.stat()
            except Exception:
                continue
            if st.st_size < min_bytes: 
                continue
            yield full, st.st_size

def sha256(path: Path, chunk=1<<20):
    h = hashlib.sha256()
    try:
        with path.open('rb') as f:
            for b in iter(lambda: f.read(chunk), b''):
                h.update(b)
        return h.hexdigest()
    except Exception:
        return None

def group_duplicates(root: Path, ignores, min_bytes):
    by_size = {}
    for p, size in iter_files(root, ignores, min_bytes):
        by_size.setdefault(size, []).append(p)
    dups = []
    for size, files in by_size.items():
        if len(files) < 2:
            continue
        by_hash = {}
        for f in files:
            h = sha256(f)
            if h:
                by_hash.setdefault(h, []).append(f)
        for h, paths in by_hash.items():
            if len(paths) > 1:
                dups.append((size, h, paths))
    return dups

def human(n):
    for unit in ['B','KiB','MiB','GiB','TiB']:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PiB"

def act_delete(paths):
    kept = paths[0]
    freed = 0
    for p in paths[1:]:
        try:
            freed += p.stat().st_size
            p.unlink()
        except Exception:
            pass
    return kept, freed

def act_hardlink(paths):
    kept = paths[0]
    freed = 0
    for p in paths[1:]:
        try:
            size = p.stat().st_size
            tmp = p.with_suffix(p.suffix + ".dedupe_tmp")
            p.unlink()  # remove file
            os.link(kept, tmp)
            tmp.rename(p)
            freed += size
        except Exception:
            pass
    return kept, freed

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--ignore', action='append', default=[])
    ap.add_argument('--min-bytes', type=int, default=1)
    ap.add_argument('--delete', action='store_true')
    ap.add_argument('--hardlink', action='store_true')
    args = ap.parse_args()

    root = Path(args.root).resolve()
    dups = group_duplicates(root, args.ignore, args.min_bytes)
    total_sets = len(dups)
    total_freed = 0
    for size, h, paths in dups:
        print(f"Size={size} Hash={h[:16]} Count={len(paths)}")
        for p in paths:
            print("  ", p)
        if args.delete:
            _, freed = act_delete(paths)
            total_freed += freed
        elif args.hardlink:
            _, freed = act_hardlink(paths)
            total_freed += freed
        print("--")

    print(f"Sets: {total_sets}")
    if args.delete or args.hardlink:
        print(f"Reclaimable (approx): {human(total_freed)}")

if __name__ == '__main__':
    main()
