
"""
66.py — rcopy: One-way directory sync with content hashing & prune
Features:
  - Copy from SRC to DST, creating/updating only changed files (by size+SHA256)
  - Optional --delete to remove files in DST that don't exist in SRC
  - Respects include/exclude globs; dry-run mode; concurrency with threads
  - Writes/reads a .rcopy.manifest.json at DST to accelerate subsequent runs
Usage:
  python 66.py SRC DST --include "*.py" --exclude ".git/*" --threads 8 --delete --dry-run
"""
import argparse, fnmatch, hashlib, json, os, shutil, threading
from pathlib import Path
from collections import deque

def sha256(path: Path, chunk=1<<20):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(chunk), b''):
            h.update(b)
    return h.hexdigest()

def iter_src(root: Path, includes, excludes):
    for p, dirs, files in os.walk(root):
        rel_dir = Path(p).relative_to(root).as_posix()
        # filter dirs
        nd = []
        for d in dirs:
            rel = f"{rel_dir}/{d}".strip("./")
            if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(d, g) for g in excludes):
                continue
            nd.append(d)
        dirs[:] = nd
        for name in files:
            rel = (Path(rel_dir) / name).as_posix().lstrip("./")
            if includes and not any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g) for g in includes):
                continue
            if any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g) for g in excludes):
                continue
            yield Path(p) / name, rel

def load_manifest(dst: Path):
    mf = dst / ".rcopy.manifest.json"
    if mf.exists():
        try:
            return json.loads(mf.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_manifest(dst: Path, data):
    mf = dst / ".rcopy.manifest.json"
    try:
        mf.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass

def plan(src: Path, dst: Path, includes, excludes, manifest):
    to_copy = []
    current = {}
    for s_full, rel in iter_src(src, includes, excludes):
        d_full = dst / rel
        try:
            st = s_full.stat()
        except Exception:
            continue
        entry = {"size": st.st_size, "hash": None}
        # compare with dst + manifest
        need = True
        if d_full.exists():
            # quick path: compare size, then hash if same
            try:
                ds = d_full.stat().st_size
            except Exception:
                ds = -1
            if ds == st.st_size:
                # compare hash; compute lazily
                old = manifest.get(rel, {})
                if old.get("size") == st.st_size and old.get("hash"):
                    entry["hash"] = old["hash"]
                else:
                    entry["hash"] = sha256(s_full)
                d_hash = old.get("dst_hash")
                if d_hash:
                    need = (entry["hash"] != d_hash)
                else:
                    # compute dst hash too (first time)
                    try:
                        d_hash_now = sha256(d_full)
                    except Exception:
                        d_hash_now = None
                    manifest.setdefault(rel, {})["dst_hash"] = d_hash_now
                    need = (entry["hash"] != d_hash_now)
            else:
                # size differs -> copy
                need = True
        if need:
            to_copy.append((s_full, d_full, rel, entry))
        current[rel] = entry
    return to_copy, current

def worker(q, results, dry_run):
    while True:
        item = None
        with results["lock"]:
            if q:
                item = q.popleft()
        if item is None:
            break
        s_full, d_full, rel, entry = item
        d_full.parent.mkdir(parents=True, exist_ok=True)
        try:
            if not dry_run:
                shutil.copy2(s_full, d_full)
            ok = True; err = None
        except Exception as e:
            ok = False; err = str(e)
        with results["lock"]:
            results["copied"].append((rel, ok, err))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--delete", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    src = Path(args.src).resolve()
    dst = Path(args.dst).resolve()
    dst.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest(dst)

    to_copy, current = plan(src, dst, args.include, args.exclude, manifest)
    print(f"Plan: copy {len(to_copy)} file(s).")
    q = deque(to_copy)
    results = {"copied": [], "lock": threading.Lock()}
    threads = [threading.Thread(target=worker, args=(q, results, args.dry_run), daemon=True) for _ in range(max(1,args.threads))]
    for t in threads: t.start()
    for t in threads: t.join()

    # prune
    removed = []
    if args.delete:
        existing = set()
        for p, _, files in os.walk(dst):
            for name in files:
                rel = Path(p).relative_to(dst) / name
                rel = rel.as_posix()
                if rel == ".rcopy.manifest.json":
                    continue
                existing.add(rel)
        wanted = set(current.keys())
        for rel in sorted(existing - wanted):
            try:
                if not args.dry_run:
                    (dst / rel).unlink()
                removed.append(rel)
            except Exception:
                pass

    # update manifest
    new_mf = {}
    for rel, meta in current.items():
        ent = {"size": meta["size"], "hash": meta["hash"] or sha256(src / rel)}
        # store dst hash = same as src hash after copy
        ent["dst_hash"] = ent["hash"]
        new_mf[rel] = ent
    if not args.dry_run:
        save_manifest(dst, new_mf)

    ok_count = sum(1 for _, ok, _ in results["copied"] if ok)
    fail = [(rel, err) for rel, ok, err in results["copied"] if not ok]
    print(f"Copied: {ok_count}/{len(to_copy)}; Deleted: {len(removed)}")
    if fail:
        print("Errors:"); 
        for rel, err in fail:
            print("  ", rel, "->", err)

if __name__ == "__main__":
    main()
