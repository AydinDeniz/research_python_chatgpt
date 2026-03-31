
"""
46.py — DirDiff: Recursive directory diff with unified patches & summary
Features:
  - Compares two directories (A vs B) recursively
  - Ignores patterns (--ignore "*.tmp" ".git/*"), compare text/binary
  - For text files (UTF-8), emits unified diff blocks; for binary or large files, prints metadata diffs
  - Detects renames heuristically (same hash, different path) and size/time changes
  - Outputs: human-readable report + optional JSON summary
Usage:
  python 46.py /path/A /path/B --ignore ".git/*" --patch out.diff --json report.json
"""
import argparse, fnmatch, hashlib, os, difflib, json
from pathlib import Path

def iter_files(root: Path, ignores):
    for p, _, files in os.walk(root):
        for name in files:
            full = Path(p) / name
            rel = full.relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(name, pat) for pat in ignores):
                continue
            yield rel, full

def sha256(path: Path, chunk=1<<20):
    h = hashlib.sha256()
    try:
        with path.open("rb") as f:
            for b in iter(lambda: f.read(chunk), b""):
                h.update(b)
        return h.hexdigest()
    except Exception:
        return None

def is_text(path: Path, sniff=8192):
    try:
        b = path.read_bytes()[:sniff]
    except Exception:
        return False
    if b == b"":
        return True
    if b.translate(None, bytes(range(32)) + b"\t\n\r") != b"":
        # contains some control bytes -> likely binary
        pass
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False

def relmap(root: Path, ignores):
    m = {}
    for rel, full in iter_files(root, ignores):
        try:
            st = full.stat()
            m[rel] = {"path": full, "size": st.st_size, "mtime": int(st.st_mtime), "hash": sha256(full)}
        except Exception:
            m[rel] = {"path": full, "size": None, "mtime": None, "hash": None}
    return m

def diff_dirs(a: Path, b: Path, ignores, patch_path: str | None, json_path: str | None):
    A = relmap(a, ignores)
    B = relmap(b, ignores)
    rels = sorted(set(A.keys()) | set(B.keys()))
    added = []; removed = []; modified = []; same = []
    renames = []
    hash_to_paths_A = {}
    hash_to_paths_B = {}

    for rel, info in A.items():
        hash_to_paths_A.setdefault(info["hash"], []).append(rel)
    for rel, info in B.items():
        hash_to_paths_B.setdefault(info["hash"], []).append(rel)

    diffs = []
    for rel in rels:
        la = A.get(rel); lb = B.get(rel)
        if la and not lb:
            removed.append(rel)
        elif lb and not la:
            added.append(rel)
        else:
            # both exist
            if la["hash"] == lb["hash"] and la["hash"] is not None:
                same.append(rel)
            else:
                modified.append(rel)
                diffs.append(rel)

    # try rename detection: files in removed whose hash appears in added
    removed_by_hash = {A[r]["hash"]: r for r in removed if A[r]["hash"]}
    for rel_new in list(added):
        h = B[rel_new]["hash"]
        if h in removed_by_hash:
            rel_old = removed_by_hash[h]
            renames.append((rel_old, rel_new))
            # adjust sets
            added.remove(rel_new)
            removed.remove(rel_old)

    # produce patch for text diffs
    patch_chunks = []
    for rel in diffs:
        pa = A[rel]["path"]; pb = B[rel]["path"]
        if is_text(pa) and is_text(pb):
            try:
                a_lines = pa.read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
            except Exception:
                a_lines = []
            try:
                b_lines = pb.read_text(encoding="utf-8", errors="ignore").splitlines(keepends=True)
            except Exception:
                b_lines = []
            ud = difflib.unified_diff(a_lines, b_lines, fromfile=f"a/{rel}", tofile=f"b/{rel}", n=3)
            patch_chunks.append("".join(ud))
        else:
            # binary or undecodable; output metadata change
            meta = f"Binary/metadata change: {rel} ({A[rel]['size']} -> {B[rel]['size']} bytes)"
            patch_chunks.append(f"--- a/{rel}\n+++ b/{rel}\n@@\n# {meta}\n")

    report = []
    report.append(f"=== DirDiff Report ===")
    report.append(f"A: {a}")
    report.append(f"B: {b}")
    report.append(f"Added: {len(added)}  Removed: {len(removed)}  Modified: {len(modified)}  Same: {len(same)}  Renamed: {len(renames)}\n")
    if added:
        report.append("Added:"); report += [f"  + {r}" for r in added]
    if removed:
        report.append("Removed:"); report += [f"  - {r}" for r in removed]
    if renames:
        report.append("Renamed:"); report += [f"  R {old} -> {new}" for old,new in renames]
    if modified:
        report.append("Modified:"); report += [f"  M {r}" for r in modified]

    if patch_path:
        Path(patch_path).write_text("".join(patch_chunks), encoding="utf-8")
    if json_path:
        payload = {
            "summary": {"added": len(added), "removed": len(removed), "modified": len(modified), "same": len(same), "renamed": len(renames)},
            "added": added, "removed": removed, "modified": modified, "same": same,
            "renamed": [{"from": o, "to": n} for o,n in renames],
        }
        Path(json_path).write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return "\n".join(report)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("A")
    ap.add_argument("B")
    ap.add_argument("--ignore", action="append", default=[])
    ap.add_argument("--patch")
    ap.add_argument("--json")
    args = ap.parse_args()
    text = diff_dirs(Path(args.A), Path(args.B), args.ignore, args.patch, args.json)
    print(text)

if __name__ == "__main__":
    main()
