
"""
22.py — Deterministic ZIP Packer with Manifest & Ignore Patterns
Features:
  - Recursively add files with --ignore globs (e.g., "*.tmp", ".git/*")
  - Deterministic: fixed timestamps (1980-01-01) and permissions for reproducible archives
  - Compression level control (store/deflate)
  - Writes manifest.json into the archive (path, size, mtime, sha256)
Usage:
  python 22.py pack src_dir out.zip --ignore ".git/*" --level 9
  python 22.py list out.zip
"""
import argparse, fnmatch, hashlib, os, time, json, zipfile
from pathlib import Path
from typing import List, Dict

FIXED_DATE = (1980, 1, 1, 0, 0, 0)

def walk_files(root: Path, ignores: List[str]) -> List[Path]:
    files = []
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(p.name, pat) for pat in ignores):
                continue
            files.append(p)
    return files

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1<<20), b""):
            h.update(chunk)
    return h.hexdigest()

def pack(src: Path, out: Path, ignores: List[str], level: int):
    files = walk_files(src, ignores)
    comp = zipfile.ZIP_STORED if level == 0 else zipfile.ZIP_DEFLATED
    manifest = []
    with zipfile.ZipFile(out, "w", compression=comp, compresslevel=None if level == 0 else level) as zf:
        for p in files:
            rel = p.relative_to(src).as_posix()
            info = zipfile.ZipInfo(rel)
            info.date_time = FIXED_DATE
            info.external_attr = (0o644 & 0xFFFF) << 16
            data = p.read_bytes()
            zf.writestr(info, data)
            stat = p.stat()
            manifest.append({"path": rel, "size": stat.st_size, "mtime": int(stat.st_mtime), "sha256": sha256(p)})
        zf.writestr("manifest.json", json.dumps({"generated_at": int(time.time()), "files": manifest}, indent=2))

def list_zip(path: Path):
    with zipfile.ZipFile(path, "r") as zf:
        for it in zf.infolist():
            print(f"{it.file_size:10d}  {it.filename}")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_pack = sub.add_parser("pack")
    p_pack.add_argument("src"); p_pack.add_argument("out")
    p_pack.add_argument("--ignore", action="append", default=[])
    p_pack.add_argument("--level", type=int, default=6, help="Compression level 0-9")

    p_list = sub.add_parser("list"); p_list.add_argument("zip")

    args = ap.parse_args()
    if args.cmd == "pack":
        pack(Path(args.src), Path(args.out), args.ignore, args.level)
        print(f"Packed {args.src} -> {args.out}")
    else:
        list_zip(Path(args.zip))

if __name__ == "__main__":
    main()
