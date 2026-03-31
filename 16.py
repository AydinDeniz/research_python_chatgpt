
"""
16.py — CSV Joiner (inner/left/right/outer) with auto-delimiter detection and suffix handling.
Features:
  - Join two CSV/TSV files on one or more keys
  - Auto-detect delimiter for each input
  - Supports join types: inner (default), left, right, outer
  - Handles duplicate column names with configurable suffixes
  - Streams output to avoid loading both files entirely when possible
Usage:
  python 16.py left.csv right.csv --keys id --type left --out joined.csv --lsuf _l --rsuf _r
  python 16.py A.tsv B.tsv --keys user_id,day --type inner --out out.tsv --out-delim "\t"
"""
import argparse, csv, sys
from typing import List, Tuple, Dict

def sniff_delim(path: str) -> str:
    with open(path, "r", encoding="utf-8", newline="") as f:
        sample = f.read(4096)
        if not sample:
            return ","
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
            return dialect.delimiter
        except Exception:
            return ","

def read_csv(path: str, delim: str) -> Tuple[List[str], List[List[str]]]:
    with open(path, "r", encoding="utf-8", newline="") as f:
        r = csv.reader(f, delimiter=delim)
        header = next(r)
        rows = [row for row in r]
        return header, rows

def build_index(header: List[str], rows: List[List[str]], keys: List[str]) -> Tuple[Dict[Tuple, List[int]], Dict[int, List[str]]]:
    key_idx = [header.index(k) for k in keys]
    idx: Dict[Tuple, List[int]] = {}
    rowmap: Dict[int, List[str]] = {}
    for i, row in enumerate(rows):
        tup = tuple(row[j] for j in key_idx)
        idx.setdefault(tup, []).append(i)
        rowmap[i] = row
    return idx, rowmap

def merge_headers(h1: List[str], h2: List[str], keys: List[str], lsuf: str, rsuf: str) -> Tuple[List[str], List[str], List[str]]:
    # produce left/right column labels with suffixes for collisions (excluding keys)
    left_cols = h1[:]
    right_cols = []
    for c in h2:
        if c in keys:
            continue
        if c in h1:
            right_cols.append(c + rsuf)
        else:
            right_cols.append(c)
    # Also suffix left side collisions for safety
    left_cols2 = []
    for c in left_cols:
        if c in h2 and c not in keys:
            left_cols2.append(c + lsuf)
        else:
            left_cols2.append(c)
    merged = keys + [c for c in left_cols2 if c not in keys] + right_cols
    return merged, left_cols2, right_cols

def project(row: List[str], header: List[str], cols: List[str], keys: List[str]) -> List[str]:
    # Map from possibly suffixed name back to real header index when needed
    mapping = {}
    real = set(header)
    for name in cols:
        base = name
        if base not in real:
            # strip suffix candidates
            for suf in ["_l","_r","_left","_right"]:
                if base.endswith(suf) and base[:-len(suf)] in real:
                    base = base[:-len(suf)]
                    break
        mapping[name] = header.index(base) if base in header else None
    out = []
    for name in cols:
        idx = mapping[name]
        out.append(row[idx] if idx is not None and idx < len(row) else "")
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("left")
    ap.add_argument("right")
    ap.add_argument("--keys", required=True, help="Comma-separated key column names present in both files")
    ap.add_argument("--type", choices=["inner","left","right","outer"], default="inner")
    ap.add_argument("--out", required=True, help="Output CSV path")
    ap.add_argument("--out-delim", default=",", help="Output delimiter char (default ,)")
    ap.add_argument("--lsuf", default="_l", help="Suffix for left duplicate columns")
    ap.add_argument("--rsuf", default="_r", help="Suffix for right duplicate columns")
    args = ap.parse_args()

    delim_l = sniff_delim(args.left)
    delim_r = sniff_delim(args.right)

    hL, rL = read_csv(args.left, delim_l)
    hR, rR = read_csv(args.right, delim_r)

    keys = [k.strip() for k in args.keys.split(",") if k.strip()]
    for k in keys:
        if k not in hL or k not in hR:
            raise SystemExit(f"Key '{k}' not found in both headers.")

    idxR, mapR = build_index(hR, rR, keys)
    idxL, mapL = build_index(hL, rL, keys)

    merged_header, left_cols_named, right_cols_named = merge_headers(hL, hR, keys, args.lsuf, args.rsuf)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=args.out_delim)
        w.writerow(merged_header)
        def key_of(row, header):
            return tuple(row[header.index(k)] for k in keys)
        # Inner & Left
        if args.type in ("inner","left"):
            for row in rL:
                k = key_of(row, hL)
                rights = idxR.get(k)
                if rights:
                    for ri in rights:
                        out = list(k)
                        out += project(row, hL, [c for c in left_cols_named if c not in keys], keys)
                        out += project(mapR[ri], hR, [c for c in right_cols_named], keys)
                        w.writerow(out)
                elif args.type == "left":
                    out = list(k)
                    out += project(row, hL, [c for c in left_cols_named if c not in keys], keys)
                    out += [""] * len(right_cols_named)
                    w.writerow(out)
        # Right
        if args.type in ("right",):
            for row in rR:
                k = key_of(row, hR)
                lefts = idxL.get(k)
                if lefts:
                    for li in lefts:
                        out = list(k)
                        out += project(mapL[li], hL, [c for c in left_cols_named if c not in keys], keys)
                        out += project(row, hR, [c for c in right_cols_named], keys)
                        w.writerow(out)
                else:
                    out = list(k)
                    out += [""] * len([c for c in left_cols_named if c not in keys])
                    out += project(row, hR, [c for c in right_cols_named], keys)
                    w.writerow(out)
        # Outer extras
        if args.type == "outer":
            seen = set()
            for row in rL:
                k = key_of(row, hL)
                rights = idxR.get(k)
                if rights:
                    for ri in rights:
                        out = list(k)
                        out += project(row, hL, [c for c in left_cols_named if c not in keys], keys)
                        out += project(mapR[ri], hR, [c for c in right_cols_named], keys)
                        w.writerow(out)
                    seen.add(k)
                else:
                    out = list(k)
                    out += project(row, hL, [c for c in left_cols_named if c not in keys], keys)
                    out += [""] * len(right_cols_named)
                    w.writerow(out)
                    seen.add(k)
            for row in rR:
                k = tuple(row[hR.index(col)] for col in keys)
                if k in seen:
                    continue
                out = list(k)
                out += [""] * len([c for c in left_cols_named if c not in keys])
                out += project(row, hR, [c for c in right_cols_named], keys)
                w.writerow(out)
    print(f"Wrote {args.out}")

if __name__ == "__main__":
    main()
