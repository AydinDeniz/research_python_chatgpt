
"""
92.py — logrotate_lite: Rotate/compress logs by size or age (gzip), keep N backups
Features:
  - Rotate files matching glob(s); conditions: --size 10MB OR --age 1d (whichever triggers first)
  - Post-rotate command (e.g., signal service); dry-run mode; verbose output
  - Naming: app.log -> app.log.1.gz, app.log.2.gz ... (older indices increase)
Usage:
  python 92.py /var/log/app/*.log --size 50MB --keep 7 --post "systemctl reload app"
  python 92.py my.log --age 1d --dry-run --verbose
"""
import argparse, glob, gzip, os, re, shutil, subprocess, sys, time
from pathlib import Path

SIZE_RX = re.compile(r"^(\d+)([KMG]B?)?$", re.I)
AGE_RX = re.compile(r"^(\d+)([smhdw])$", re.I)

def parse_size(s):
    m = SIZE_RX.match(s)
    if not m: raise SystemExit(f"Bad size: {s}")
    n = int(m.group(1)); u = (m.group(2) or "").upper()
    mult = 1
    if u.startswith("K"): mult = 1024
    elif u.startswith("M"): mult = 1024**2
    elif u.startswith("G"): mult = 1024**3
    return n*mult

def parse_age(s):
    m = AGE_RX.match(s)
    if not m: raise SystemExit(f"Bad age: {s}")
    n = int(m.group(1)); u = m.group(2).lower()
    mult = {"s":1,"m":60,"h":3600,"d":86400,"w":604800}[u]
    return n*mult

def gzip_file(src: Path, dst: Path):
    with open(src, "rb") as f_in, gzip.open(dst, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out)
    src.unlink()

def rotate_one(path: Path, keep: int, verbose=False):
    # shift: .(keep-1).gz -> .keep.gz ... .1.gz -> .2.gz
    for i in range(keep, 0, -1):
        old = Path(f"{path}.{i}.gz")
        if old.exists():
            if i == keep:
                old.unlink()
            else:
                old.rename(Path(f"{path}.{i+1}.gz"))
    # current -> .1.gz
    tmp = Path(f"{path}.rotate_tmp")
    path.rename(tmp)
    gzip_file(tmp, Path(f"{path}.1.gz"))
    if verbose: print(f"Rotated {path} -> {path}.1.gz")

def should_rotate(path: Path, size_bytes, age_seconds):
    st = path.stat()
    if size_bytes and st.st_size >= size_bytes:
        return True
    if age_seconds:
        return (time.time() - st.st_mtime) >= age_seconds
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("patterns", nargs="+")
    ap.add_argument("--size", help="e.g., 10MB")
    ap.add_argument("--age", help="e.g., 1d")
    ap.add_argument("--keep", type=int, default=5)
    ap.add_argument("--post")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    size_bytes = parse_size(args.size) if args.size else None
    age_seconds = parse_age(args.age) if args.age else None

    files = []
    for pat in args.patterns:
        files.extend([Path(p) for p in glob.glob(pat)])
    rotated = []
    for f in files:
        if not f.exists() or not f.is_file(): 
            if args.verbose: print(f"Skip {f}")
            continue
        if should_rotate(f, size_bytes, age_seconds):
            if args.dry_run:
                print(f"Would rotate {f}")
            else:
                rotate_one(f, args.keep, args.verbose)
                rotated.append(str(f))
        elif args.verbose:
            print(f"No rotation needed for {f}")
    if args.post and rotated and not args.dry_run:
        rc = subprocess.call(args.post, shell=True)
        if args.verbose:
            print(f"Post-rotate command rc={rc}")
    if args.verbose:
        print(f"Rotated {len(rotated)} file(s).")

if __name__ == "__main__":
    main()
