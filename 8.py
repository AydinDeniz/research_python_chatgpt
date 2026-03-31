
"""
8.py — Directory integrity manifest: hash (SHA-256), size, mtime; verify later.
Supports ignore globs and multithreaded hashing.
Usage:
  # Create manifest
  python 8.py create ./mydir -o manifest.json --ignore "*.tmp" --ignore ".git/*"
  # Verify manifest
  python 8.py verify manifest.json ./mydir
"""
import argparse, hashlib, json, os, fnmatch, concurrent.futures, time
from pathlib import Path
from typing import Dict, List, Tuple

def should_ignore(path: Path, patterns: List[str], root: Path) -> bool:
    rel = path.relative_to(root).as_posix()
    for p in patterns:
        if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(path.name, p):
            return True
    return False

def hash_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(chunk_size)
            if not b:
                break
            h.update(b)
    return h.hexdigest()

def build_manifest(root: Path, ignores: List[str], workers: int = 4) -> Dict[str, Dict]:
    files: List[Path] = []
    for p in root.rglob("*"):
        if p.is_file() and not should_ignore(p, ignores, root):
            files.append(p)
    results: Dict[str, Dict] = {}
    start = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(hash_file, p): p for p in files}
        for fut in concurrent.futures.as_completed(futs):
            p = futs[fut]
            digest = fut.result()
            stat = p.stat()
            results[p.relative_to(root).as_posix()] = {
                "sha256": digest,
                "size": stat.st_size,
                "mtime": int(stat.st_mtime),
            }
    dur = time.time() - start
    return {"root": str(root.resolve()), "generated_at": int(time.time()), "files": results, "duration_s": round(dur,2)}

def verify_manifest(manifest: Dict, root: Path, workers: int = 4) -> Tuple[List[str], List[str], List[str]]:
    expected = manifest["files"]
    missing: List[str] = []
    changed: List[str] = []
    extra: List[str] = []

    # compute current hashes for expected files
    def compute(rel):
        p = root / rel
        if not p.exists() or not p.is_file():
            return (rel, None)
        return (rel, hash_file(p))

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        for rel, digest in ex.map(compute, expected.keys()):
            if digest is None:
                missing.append(rel)
            elif digest != expected[rel]["sha256"]:
                changed.append(rel)

    # Find extras
    current = set()
    for p in root.rglob("*"):
        if p.is_file():
            current.add(p.relative_to(root).as_posix())
    for rel in sorted(current - set(expected.keys())):
        extra.append(rel)

    return missing, changed, extra

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    ap_create = sub.add_parser("create")
    ap_create.add_argument("root")
    ap_create.add_argument("-o","--output", required=True)
    ap_create.add_argument("--ignore", action="append", default=[])
    ap_create.add_argument("--workers", type=int, default=4)

    ap_verify = sub.add_parser("verify")
    ap_verify.add_argument("manifest")
    ap_verify.add_argument("root")
    ap_verify.add_argument("--workers", type=int, default=4)

    args = ap.parse_args()

    if args.cmd == "create":
        root = Path(args.root).resolve()
        mf = build_manifest(root, args.ignore, args.workers)
        Path(args.output).write_text(json.dumps(mf, indent=2), encoding="utf-8")
        print(f"Manifest written to {args.output} ({len(mf['files'])} files in {mf['duration_s']}s)")
    else:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        root = Path(args.root).resolve()
        missing, changed, extra = verify_manifest(manifest, root, args.workers)
        report = {"missing": missing, "changed": changed, "extra": extra}
        print(json.dumps(report, indent=2))
        # Exit code reflects integrity
        import sys
        sys.exit(0 if not (missing or changed) else 1)

if __name__ == "__main__":
    main()
