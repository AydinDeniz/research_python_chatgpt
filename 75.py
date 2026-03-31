
"""
75.py — csvclean: Normalize headers/whitespace, drop duplicates, reorder columns
Features:
  - Header normalization: strip spaces, lower or upper, replace spaces with underscores
  - Trim cell whitespace; optional collapse internal spaces
  - Drop duplicate rows by key columns or entire row; keep first by default
  - Reorder/select columns via --cols a,b,c
Usage:
  python 75.py data.csv --out clean.csv --lower --underscores --key id --cols id,name,email
"""
import argparse, csv
from pathlib import Path

def norm_header(name, lower=False, upper=False, underscores=False):
    s = name.strip()
    if lower: s = s.lower()
    if upper: s = s.upper()
    if underscores: s = "_".join(s.split())
    return s

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvfile")
    ap.add_argument("--out", required=True)
    ap.add_argument("--lower", action="store_true")
    ap.add_argument("--upper", action="store_true")
    ap.add_argument("--underscores", action="store_true")
    ap.add_argument("--collapse", action="store_true", help="Collapse internal whitespace to single space")
    ap.add_argument("--key", action="append", help="Key columns for duplicate detection")
    ap.add_argument("--cols", help="Comma-separated output columns (select/reorder)")
    ap.add_argument("--delimiter", default=",")
    args = ap.parse_args()

    with open(args.csvfile, "r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f, delimiter=args.delimiter)
        header = next(rdr)
        new_header = [norm_header(h, args.lower, args.upper, args.underscores) for h in header]
        data = []
        for row in rdr:
            out = []
            for val in row:
                v = val.strip()
                if args.collapse:
                    v = " ".join(v.split())
                out.append(v)
            data.append(out)
    # duplicate filtering
    seen = set()
    keep = []
    if args.key:
        # map old header to new
        idx = [i for i,h in enumerate(header) if norm_header(h, args.lower, args.upper, args.underscores) in set(args.key)]
        for r in data:
            key = tuple(r[i] for i in idx)
            if key in seen: continue
            seen.add(key); keep.append(r)
    else:
        for r in data:
            tup = tuple(r)
            if tup in seen: continue
            seen.add(tup); keep.append(r)

    # column selection/reorder
    out_header = new_header
    out_rows = keep
    if args.cols:
        want = [c.strip() for c in args.cols.split(",")]
        idx = [new_header.index(c) for c in want]
        out_header = want
        out_rows = [[r[i] if i < len(r) else "" for i in idx] for r in keep]

    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=args.delimiter)
        w.writerow(out_header); w.writerows(out_rows)
    print(f"Wrote {args.out}: rows={len(out_rows)} (from {len(data)})")

if __name__ == "__main__":
    main()
