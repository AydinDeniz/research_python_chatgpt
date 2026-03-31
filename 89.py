
"""
89.py — csvprofile: Column profiler for CSVs (types, nulls, uniques, stats, top-k)
Features:
  - Infers type per column (int/float/text/date-like); counts null/blank; cardinality & top-10 frequent
  - For numeric: min, max, mean, stddev, p50, p90, p99; for text: avg length; reports parse errors
  - Handles custom delimiter; prints Markdown or JSON report
Usage:
  python 89.py data.csv --delimiter ";" --json report.json
"""
import argparse, csv, json, math, re, statistics
from datetime import datetime
from collections import Counter, defaultdict
from pathlib import Path

DATE_RX = re.compile(r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?")

def parse_num(s):
    try:
        if s.strip() == "": return None
        if re.fullmatch(r"[+-]?\d+", s): return int(s)
        return float(s)
    except Exception:
        return None

def parse_date(s):
    if not s or not DATE_RX.match(s): return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try: return datetime.strptime(s, fmt)
        except Exception: pass
    return None

def quantiles(arr, qs=(0.5, 0.9, 0.99)):
    if not arr: return [float("nan")] * len(qs)
    a = sorted(arr); n = len(a)
    res = []
    for q in qs:
        idx = q*(n-1)
        lo = max(0, int(math.floor(idx))); hi = min(n-1, int(math.ceil(idx)))
        if lo == hi: res.append(a[lo])
        else:
            frac = idx - lo
            res.append(a[lo]*(1-frac) + a[hi]*frac)
    return res

def profile(csvfile, delim):
    with open(csvfile, "r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f, delimiter=delim)
        header = next(rdr)
        cols = [[] for _ in header]
        for row in rdr:
            for i, h in enumerate(header):
                cols[i].append(row[i] if i < len(row) else "")
    report = {}
    for i, name in enumerate(header):
        vals = cols[i]
        blanks = sum(1 for v in vals if v.strip() == "")
        nums = [parse_num(v) for v in vals]
        num_ok = [x for x in nums if x is not None and not isinstance(x, bool)]
        dates = [parse_date(v) for v in vals]
        date_ok = [d for d in dates if d is not None]
        typ = "text"
        if num_ok and sum(1 for x in num_ok if isinstance(x, float) and not float(x).is_integer()) > 0:
            typ = "float"
        elif num_ok:
            typ = "int"
        elif date_ok:
            typ = "date"
        top = Counter([v for v in vals if v.strip()]).most_common(10)
        item = {
            "type": typ,
            "count": len(vals),
            "nulls": blanks,
            "unique": len(set(vals)),
            "top": top
        }
        if typ in ("int","float"):
            arr = [float(x) for x in num_ok]
            if arr:
                mn, mx = min(arr), max(arr)
                mean = sum(arr)/len(arr)
                std = statistics.pstdev(arr) if len(arr) > 1 else 0.0
                p50, p90, p99 = quantiles(arr)
                item.update({"min": mn, "max": mx, "mean": mean, "stddev": std, "p50": p50, "p90": p90, "p99": p99})
        elif typ == "text":
            lens = [len(v) for v in vals if v]
            item.update({"avg_len": (sum(lens)/len(lens)) if lens else 0.0})
        elif typ == "date":
            if date_ok:
                mn = min(date_ok).isoformat(sep=" ")
                mx = max(date_ok).isoformat(sep=" ")
                item.update({"min": mn, "max": mx})
        report[name] = item
    return report

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvfile")
    ap.add_argument("--delimiter", default=",")
    ap.add_argument("--json")
    args = ap.parse_args()
    rep = profile(args.csvfile, args.delimiter)
    if args.json:
        Path(args.json).write_text(json.dumps(rep, indent=2), encoding="utf-8"); print(f"Wrote {args.json}")
    else:
        # Markdown
        lines = []
        for col, r in rep.items():
            lines.append(f"### {col}")
            lines.append("")
            for k, v in r.items():
                lines.append(f"- **{k}**: {v}")
            lines.append("")
        print("\n".join(lines))

if __name__ == "__main__":
    main()
