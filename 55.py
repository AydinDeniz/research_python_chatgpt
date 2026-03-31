
"""
55.py — Time Series Resampler & Aggregator (CSV, no pandas)
Features:
  - Reads a CSV with a timestamp column (ISO 8601 or "%Y-%m-%d %H:%M:%S")
  - Resamples into fixed intervals (minute/hour/day) and computes aggregates for numeric columns
  - Aggregations: sum, mean, min, max, count; multiple aggregations per column supported
  - Handles missing intervals (fills with NaNs or zeros via --fill zero/na)
Usage:
  python 55.py data.csv --ts timestamp --freq hour --agg "value=sum,mean" --out out.csv
"""
import argparse, csv, math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

def parse_dt(s: str):
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            pass
    # best-effort: try fromisoformat (Python 3.11 handles "Z"? not fully)
    try:
        return datetime.fromisoformat(s.replace("Z","+00:00").split("+")[0])
    except Exception:
        raise ValueError(f"Unrecognized datetime: {s}")

def floor_dt(dt: datetime, freq: str):
    if freq == "minute":
        return dt.replace(second=0, microsecond=0)
    if freq == "hour":
        return dt.replace(minute=0, second=0, microsecond=0)
    if freq == "day":
        return dt.replace(hour=0, minute=0, second=0, microsecond=0)
    raise ValueError("freq must be minute/hour/day")

def parse_aggs(spec: str) -> Dict[str, List[str]]:
    # "col=sum,mean;other=min,max"
    out = {}
    for part in spec.split(";"):
        part = part.strip()
        if not part:
            continue
        name, ops = part.split("=", 1)
        out[name.strip()] = [o.strip() for o in ops.split(",") if o.strip()]
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvfile")
    ap.add_argument("--ts", required=True, help="Timestamp column name")
    ap.add_argument("--freq", choices=["minute","hour","day"], default="hour")
    ap.add_argument("--agg", required=True, help='Aggregation spec, e.g., "value=sum,mean;price=max"')
    ap.add_argument("--fill", choices=["zero","na"], default="na")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    aggs = parse_aggs(args.agg)
    with open(args.csvfile, "r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f)
        header = next(rdr)
        col_idx = {h:i for i,h in enumerate(header)}
        if args.ts not in col_idx:
            raise SystemExit(f"missing timestamp column {args.ts!r}")
        idxs = {col: col_idx[col] for col in aggs.keys()}
        rows = [row for row in rdr]

    buckets: Dict[datetime, Dict[str, List[float]]] = {}
    min_t = None; max_t = None
    for r in rows:
        try:
            dt = parse_dt(r[col_idx[args.ts]])
        except Exception:
            continue
        key = floor_dt(dt, args.freq)
        if min_t is None or key < min_t: min_t = key
        if max_t is None or key > max_t: max_t = key
        slot = buckets.setdefault(key, {c: [] for c in aggs.keys()})
        for col, i in idxs.items():
            try:
                slot[col].append(float(r[i]))
            except Exception:
                pass

    # generate all intervals
    step = {"minute": timedelta(minutes=1), "hour": timedelta(hours=1), "day": timedelta(days=1)}[args.freq]
    timeline = []
    t = min_t
    while t is not None and max_t is not None and t <= max_t:
        timeline.append(t)
        t += step

    out_header = [args.ts]
    for col, ops in aggs.items():
        for op in ops:
            out_header.append(f"{col}_{op}")
    out_rows = []
    for t in timeline:
        slot = buckets.get(t, {c: [] for c in aggs.keys()})
        row = [t.strftime("%Y-%m-%d %H:%M:%S")]
        for col, ops in aggs.items():
            arr = slot.get(col, [])
            for op in ops:
                if not arr:
                    row.append("0" if args.fill == "zero" and op in ("sum","count") else ("nan" if args.fill == "na" else ""))
                else:
                    if op == "sum": row.append(str(sum(arr)))
                    elif op == "mean": row.append(str(sum(arr)/len(arr)))
                    elif op == "min": row.append(str(min(arr)))
                    elif op == "max": row.append(str(max(arr)))
                    elif op == "count": row.append(str(len(arr)))
                    else: row.append("")
        out_rows.append(row)

    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(out_header); w.writerows(out_rows)
    print(f"Wrote {args.out} with {len(out_rows)} rows.")

if __name__ == "__main__":
    main()
