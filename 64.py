
"""
64.py — csvpivot: Pivot table generator (no pandas)
Features:
  - Group by one or more row keys; optional column pivot; aggregate numeric columns
  - Aggregations: sum, mean, min, max, count; multiple measures supported "col:sum,mean;col2:max"
  - Outputs a CSV where columns are keys + pivoted measures (or tall if no --cols)
Usage:
  python 64.py data.csv --rows region,product --cols quarter --vals sales:sum,mean --out pivot.csv
"""
import argparse, csv, math
from collections import defaultdict
from pathlib import Path

def parse_vals(spec):
    # "sales:sum,mean;price:max"
    out = {}
    for part in spec.split(";"):
        if not part.strip(): continue
        name, ops = part.split(":", 1)
        out[name.strip()] = [o.strip() for o in ops.split(",") if o.strip()]
    return out

def agg_apply(arr, op):
    if op == "sum": return sum(arr) if arr else 0.0
    if op == "mean": return (sum(arr)/len(arr)) if arr else float("nan")
    if op == "min": return min(arr) if arr else float("nan")
    if op == "max": return max(arr) if arr else float("nan")
    if op == "count": return len(arr)
    return float("nan")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvfile")
    ap.add_argument("--rows", required=True, help="Comma-separated row key columns")
    ap.add_argument("--cols", help="Single column to pivot as columns; optional")
    ap.add_argument("--vals", required=True, help='Measures, e.g., "sales:sum,mean;price:max"')
    ap.add_argument("--out", required=True)
    ap.add_argument("--delimiter", default=",")
    args = ap.parse_args()

    row_keys = [s.strip() for s in args.rows.split(",") if s.strip()]
    vals = parse_vals(args.vals)
    with open(args.csvfile, "r", encoding="utf-8", newline="") as f:
        rdr = csv.DictReader(f, delimiter=args.delimiter)
        data = list(rdr)
    # collect groups
    groups = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    col_values = set()
    for r in data:
        try:
            rk = tuple(r[k] for k in row_keys)
        except KeyError as e:
            raise SystemExit(f"Missing row key {e}")
        colkey = r[args.cols] if args.cols else None
        if args.cols: col_values.add(colkey)
        for col in vals.keys():
            try:
                v = float(r[col])
                groups[rk][colkey][col].append(v)
            except Exception:
                pass
    col_list = sorted(col_values) if args.cols else [None]
    # header
    header = list(row_keys)
    if args.cols:
        for ck in col_list:
            for col, ops in vals.items():
                for op in ops:
                    header.append(f"{ck}:{col}_{op}")
    else:
        for col, ops in vals.items():
            for op in ops:
                header.append(f"{col}_{op}")
    out_rows = []
    for rk, colmap in sorted(groups.items()):
        row = list(rk)
        if args.cols:
            for ck in col_list:
                measures = colmap.get(ck, {})
                for col, ops in vals.items():
                    arr = measures.get(col, [])
                    for op in ops:
                        row.append(str(agg_apply(arr, op)))
        else:
            measures = colmap.get(None, {})
            for col, ops in vals.items():
                arr = measures.get(col, [])
                for op in ops:
                    row.append(str(agg_apply(arr, op)))
        out_rows.append(row)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(out_rows)
    print(f"Wrote {args.out} with {len(out_rows)} rows.")

if __name__ == "__main__":
    main()
