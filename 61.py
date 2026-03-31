
"""
61.py — logrotate-lite: Size/age-based rotator with gzip and retention
Features:
  - Rotate one or more files when size exceeds --max-bytes or when mtime is older than --max-age days
  - Copytruncate or move strategy; gz-compress rotated files; keep N generations
  - Patterns via globs; dry-run mode; per-file summary
Usage:
  python 61.py "/var/log/*.log" --max-bytes 5_000_000 --keep 7 --gzip
  python 61.py app.log --max-age 3 --copytruncate --keep 5 --dry-run
"""
import argparse, glob, gzip, os, shutil, time
from pathlib import Path

def human(n):
    for u in ["B","KiB","MiB","GiB","TiB"]:
        if n < 1024: return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PiB"

def should_rotate(p: Path, max_bytes: int|None, max_age_days: int|None):
    try:
        st = p.stat()
    except Exception:
        return False, "missing"
    by_size = max_bytes is not None and st.st_size >= max_bytes
    by_age = False
    if max_age_days is not None:
        by_age = (time.time() - st.st_mtime) >= (max_age_days * 86400)
    reason = "size" if by_size else ("age" if by_age else "")
    return (by_size or by_age), reason

def rotate_one(path: Path, keep: int, gzip_out: bool, copytruncate: bool, dry_run: bool):
    # shift existing .N(.gz)
    def existing():
        out = []
        for i in range(1, keep+10):
            for gz in (False, True):
                sfx = f".{i}" + (".gz" if gz else "")
                cand = path.with_name(path.name + sfx)
                if cand.exists():
                    out.append((i, gz, cand))
        out.sort(key=lambda x: x[0], reverse=True)
        return out
    for i, gz, p in existing():
        if i >= keep:
            if dry_run: print("  delete", p); 
            else:
                try: p.unlink()
                except Exception: pass
            continue
        new = path.with_name(path.name + f".{i+1}" + (".gz" if gz else ""))
        if dry_run: print("  rename", p, "->", new)
        else:
            try: p.replace(new)
            except Exception: pass
    # now roll current to .1
    dst = path.with_name(path.name + ".1")
    if dry_run:
        print("  rotate", path, "->", dst, "(copytruncate" if copytruncate else "(move", ")")
    else:
        if copytruncate:
            try:
                shutil.copy2(path, dst)
                open(path, "w").close()
            except Exception as e:
                print("  error copytruncate:", e)
        else:
            try:
                path.replace(dst)
            except Exception as e:
                print("  error move:", e)
    if gzip_out:
        gz = Path(str(dst) + ".gz")
        if dry_run:
            print("  gzip", dst, "->", gz)
        else:
            try:
                with open(dst, "rb") as f_in, gzip.open(gz, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
                dst.unlink(missing_ok=True)
            except Exception as e:
                print("  gzip error:", e)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+", help="Files or globs to rotate")
    ap.add_argument("--max-bytes", type=int)
    ap.add_argument("--max-age", type=int, help="Days")
    ap.add_argument("--keep", type=int, default=5)
    ap.add_argument("--gzip", action="store_true")
    ap.add_argument("--copytruncate", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    files = []
    for pat in args.paths:
        files.extend([Path(p) for p in glob.glob(pat)])
    seen = set(); files = [p for p in files if not (p in seen or seen.add(p))]

    for f in files:
        do, reason = should_rotate(f, args.max_bytes, args.max_age)
        try:
            st = f.stat()
            size = st.st_size; age_days = (time.time() - st.st_mtime)/86400
        except Exception:
            size = 0; age_days = 0
        print(f"{f}: size={human(size)} age={age_days:.2f}d -> rotate={do} reason={reason}")
        if do:
            rotate_one(f, args.keep, args.gzip, args.copytruncate, args.dry_run)

if __name__ == "__main__":
    main()
