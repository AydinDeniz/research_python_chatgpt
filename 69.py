
"""
69.py — csvjoin: Join two CSVs by key(s) (inner/left/right/full)
Features:
  - Keys: one or more columns (names may differ per file via --key-a/--key-b)
  - Join types: inner (default), left, right, full
  - Outputs combined rows with suffixes for duplicate column names
Usage:
  python 69.py A.csv B.csv --key-a id --key-b id --type left --out out.csv
"""
import argparse, csv
from pathlib import Path

def load(path: Path):
    with path.open("r", encoding="utf-8", newline="") as f:
        rdr = csv.DictReader(f)
        rows = list(rdr)
        return rdr.fieldnames, rows

def make_key(row, keys):
    return tuple(row[k] for k in keys)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--key-a", action="append", required=True)
    ap.add_argument("--key-b", action="append", required=True)
    ap.add_argument("--type", choices=["inner","left","right","full"], default="inner")
    ap.add_argument("--out", required=True)
    ap.add_argument("--suffix-a", default="_a")
    ap.add_argument("--suffix-b", default="_b")
    args = ap.parse_args()

    ah, ar = load(Path(args.a))
    bh, br = load(Path(args.b))
    a_keys = args.key_a; b_keys = args.key_b
    a_idx = {}; b_idx = {}
    for r in ar:
        a_idx.setdefault(make_key(r, a_keys), []).append(r)
    for r in br:
        b_idx.setdefault(make_key(r, b_keys), []).append(r)

    # header
    out_cols = []
    a_only = [c for c in ah if c not in a_keys]
    b_only = [c for c in bh if c not in b_keys]
    out_cols.extend(a_keys)
    out_cols.extend([c + args.suffix_a if c in b_only else c for c in a_only])
    out_cols.extend([c + args.suffix_b if c in a_only else c for c in b_only])

    def combine(ka, arow, brow):
        base = list(ka)
        for c in a_only: base.append(arow.get(c, ""))
        for c in b_only: base.append(brow.get(c, ""))
        return base

    seen_keys = set()
    out_rows = []

    # joins
    if args.type in ("inner","left","full"):
        for ka, arows in a_idx.items():
            if ka in b_idx:
                for arw in arows:
                    for brw in b_idx[ka]:
                        out_rows.append(combine(ka, arw, brw))
                seen_keys.add(ka)
            elif args.type in ("left","full"):
                for arw in arows:
                    out_rows.append(combine(ka, arw, {}))
                seen_keys.add(ka)

    if args.type in ("right","full"):
        for kb, brows in b_idx.items():
            if kb not in seen_keys:
                for brw in brows:
                    out_rows.append(combine(kb, {}, brw))

    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(out_cols); w.writerows(out_rows)
    print(f"Wrote {args.out} with {len(out_rows)} rows.")

if __name__ == "__main__":
    main()
