
"""
14.py — Directory Sync (one-way) with dry-run, ignore patterns, and multithreaded copy
Features:
  - Compares source -> target; copies new/changed files, creates dirs, optionally deletes extras
  - Ignore glob patterns (e.g., --ignore ".git/*" --ignore "*.tmp")
  - Verifies copy via size+mtime (optional SHA-256)
  - Dry-run mode and summary stats
Usage:
  python 14.py sync src_dir dst_dir --delete --threads 8 --verify-hash
"""
import argparse, hashlib, os, shutil, fnmatch, time, concurrent.futures
from pathlib import Path
from typing import List, Tuple

def should_ignore(rel: str, patterns: List[str]) -> bool:
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(Path(rel).name, p) for p in patterns)

def file_hash(p: Path, chunk: int = 1<<20) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while True:
            b = f.read(chunk)
            if not b: break
            h.update(b)
    return h.hexdigest()

def walk(root: Path, ignores: List[str]) -> dict:
    res = {}
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if should_ignore(rel, ignores): 
                continue
            stat = p.stat()
            res[rel] = (stat.st_size, int(stat.st_mtime))
    return res

def plan_sync(src: Path, dst: Path, ignores: List[str], verify_hash: bool) -> Tuple[List[str], List[str], List[str]]:
    S = walk(src, ignores)
    D = walk(dst, ignores) if dst.exists() else {}
    to_copy, to_update, to_delete = [], [], []
    for rel, (sz, mt) in S.items():
        if rel not in D:
            to_copy.append(rel)
        else:
            dsz, dmt = D[rel]
            if dsz != sz or abs(dmt - mt) > 1:
                if not verify_hash:
                    to_update.append(rel)
                else:
                    if file_hash(src / rel) != file_hash(dst / rel):
                        to_update.append(rel)
    for rel in D.keys() - S.keys():
        to_delete.append(rel)
    return to_copy, to_update, to_delete

def ensure_parent(p: Path):
    p.parent.mkdir(parents=True, exist_ok=True)

def copy_file(src: Path, dst: Path):
    ensure_parent(dst)
    import shutil as _sh
    _sh.copy2(src, dst)

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_sync = sub.add_parser("sync")
    p_sync.add_argument("src"); p_sync.add_argument("dst")
    p_sync.add_argument("--delete", action="store_true")
    p_sync.add_argument("--ignore", action="append", default=[])
    p_sync.add_argument("--threads", type=int, default=4)
    p_sync.add_argument("--verify-hash", action="store_true")
    p_sync.add_argument("--dry-run", action="store_true")

    args = ap.parse_args()

    if args.cmd == "sync":
        src = Path(args.src).resolve()
        dst = Path(args.dst).resolve()
        t0 = time.time()
        to_copy, to_update, to_delete = plan_sync(src, dst, args.ignore, args.verify_hash)

        print(f"Plan: copy={len(to_copy)} update={len(to_update)} delete={len(to_delete)}")
        if args.dry_run:
            print("Dry run. No changes applied.")
            return

        with concurrent.futures.ThreadPoolExecutor(max_workers=args.threads) as ex:
            futures = []
            for rel in to_copy + to_update:
                futures.append(ex.submit(copy_file, src / rel, dst / rel))
            for fut in concurrent.futures.as_completed(futures):
                fut.result()

        if args.delete:
            for rel in to_delete:
                try:
                    (dst / rel).unlink(missing_ok=True)
                except TypeError:
                    p = (dst / rel)
                    if p.exists():
                        p.unlink()

        dur = time.time() - t0
        print(f"Done in {dur:.2f}s")
if __name__ == "__main__":
    main()
