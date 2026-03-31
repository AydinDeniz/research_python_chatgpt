
"""
93.py — dirdiffx: Directory tree diff with hashing and JSON patch output
Features:
  - Compares A and B; detects added/removed/modified files
  - Modification is determined by size and SHA256 (configurable: --fast to use mtime+size)
  - Outputs human summary and optional JSON patch (with hashes) to reproduce changes
Usage:
  python 93.py dirA dirB --json patch.json
"""
import argparse, hashlib, os, json
from pathlib import Path

def sha256(path: Path, chunk=1<<20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()

def scan(root: Path, fast=False):
    files = {}
    for p, _, fs in os.walk(root):
        for name in fs:
            full = Path(p)/name
            rel = full.relative_to(root).as_posix()
            st = full.stat()
            if fast:
                files[rel] = {"size": st.st_size, "mtime": int(st.st_mtime)}
            else:
                files[rel] = {"size": st.st_size, "hash": sha256(full)}
    return files

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("A"); ap.add_argument("B")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--json")
    args = ap.parse_args()
    A = Path(args.A); B = Path(args.B)
    a = scan(A, args.fast); b = scan(B, args.fast)
    add = sorted(list(b.keys() - a.keys()))
    rem = sorted(list(a.keys() - b.keys()))
    mod = []
    for k in a.keys() & b.keys():
        if a[k] != b[k]:
            mod.append(k)
    summary = {"added": add, "removed": rem, "modified": sorted(mod)}
    print(json.dumps(summary, indent=2))
    if args.json:
        patch = {"A": str(A), "B": str(B), "fast": args.fast, "A_meta": a, "B_meta": b, "diff": summary}
        Path(args.json).write_text(json.dumps(patch, indent=2), encoding="utf-8")
        print(f"Wrote {args.json}")

if __name__ == "__main__":
    main()
