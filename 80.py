
"""
80.py — jsonl-agg: Aggregate JSON Lines by key(s) with numeric measures
"""
import argparse, csv, json
from collections import defaultdict
from pathlib import Path

def parse_vals(spec):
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
    ap.add_argument("jsonl")
    ap.add_argument("--group", required=True, help="Comma-separated group-by keys present in each JSON object")
    ap.add_argument("--vals", required=True, help='Measures, e.g., "amount:sum,mean;price:max"')
    ap.add_argument("--csv")
    ap.add_argument("--json")
    args = ap.parse_args()

    groups = defaultdict(lambda: defaultdict(list))
    vals = parse_vals(args.vals)
    group_keys = [s.strip() for s in args.group.split(",") if s.strip()]
    total = 0
    for line in Path(args.jsonl).read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        total += 1
        key = tuple(obj.get(k, "") for k in group_keys)
        for col in vals.keys():
            v = obj.get(col)
            try:
                v = float(v)
            except Exception:
                continue
            groups[key][col].append(v)

    header = list(group_keys)
    for col, ops in vals.items():
        for op in ops:
            header.append(f"{col}_{op}")
    rows = []
    for key, measures in groups.items():
        row = list(key)
        for col, ops in vals.items():
            arr = measures.get(col, [])
            for op in ops:
                row.append(str(agg_apply(arr, op)))
        rows.append(row)

    if args.csv:
        with open(args.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(rows)
        print(f"Wrote {args.csv} with {len(rows)} rows (from {total} lines).")
    if args.json or not args.csv:
        rep = {"header": header, "rows": rows, "groups": len(rows), "lines": total}
        if args.json:
            Path(args.json).write_text(json.dumps(rep, indent=2), encoding="utf-8")
            print(f"Wrote {args.json}")
        else:
            print(json.dumps(rep, indent=2))

if __name__ == "__main__":
    main()
