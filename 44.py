
"""
44.py — Deterministic TAR/GZ Packer with Manifest
Features:
  - Creates .tar or .tar.gz with fixed metadata (mtime=0, uid/gid=0, uname/gname="")
  - Ignore glob patterns; store manifest.json (path, size, sha256)
  - List contents
Usage:
  python 44.py pack src out.tar.gz --ignore ".git/*"
  python 44.py list out.tar.gz
"""
import argparse, fnmatch, hashlib, os, tarfile, json
from pathlib import Path
from typing import List

def sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1<<20), b""):
            h.update(b)
    return h.hexdigest()

def walk(root: Path, ignores: List[str]) -> list[Path]:
    out = []
    for p, _, files in os.walk(root):
        for name in files:
            full = Path(p) / name
            rel = full.relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(name, g) for g in ignores):
                continue
            out.append(full)
    return out

def pack(src: Path, out: Path, ignores: List[str]):
    files = walk(src, ignores)
    gz = out.suffixes[-1] == ".gz"
    mode = "w:gz" if gz else "w"
    manifest = []
    with tarfile.open(out, mode) as tf:
        for f in files:
            rel = f.relative_to(src)
            ti = tarfile.TarInfo(str(rel).replace("\\","/"))
            st = f.stat()
            data = f.read_bytes()
            ti.size = len(data)
            ti.mtime = 0
            ti.uid = ti.gid = 0
            ti.uname = ti.gname = ""
            tf.addfile(ti, io.BytesIO(data))
            manifest.append({"path": ti.name, "size": ti.size, "sha256": sha256(f)})
        # add manifest
        import io, time
        mdata = json.dumps({"generated_at": int(time.time()), "files": manifest}, indent=2).encode("utf-8")
        mi = tarfile.TarInfo("manifest.json"); mi.size = len(mdata); mi.mtime = 0; mi.uid = mi.gid = 0; mi.uname = mi.gname = ""
        tf.addfile(mi, io.BytesIO(mdata))
    print(f"Packed {len(files)} files into {out}")

def list_contents(path: Path):
    with tarfile.open(path, "r:*") as tf:
        for m in tf.getmembers():
            print(f"{m.size:10d}  {m.name}")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack")
    p.add_argument("src"); p.add_argument("out")
    p.add_argument("--ignore", action="append", default=[])
    p2 = sub.add_parser("list"); p2.add_argument("tar")
    args = ap.parse_args()
    if args.cmd == "pack":
        pack(Path(args.src), Path(args.out), args.ignore)
    else:
        list_contents(Path(args.tar))

if __name__ == "__main__":
    main()
