
"""
11.py — CSV Profiler & Type Inference
Features:
  - Reads CSV/TSV (auto delimiter detection) from file or stdin
  - Type inference per column: integer, float, boolean, date (ISO-like), string
  - Computes stats: count, nulls, distinct, min/max, mean, stddev (for numeric), sample values
  - Reports per-column issues (e.g., mixed types, parse failures)
  - Optional: write a concise Markdown report
Usage:
  python 11.py data.csv --limit 200000 --out report.md
  cat data.tsv | python 11.py --out report.md
"""
import csv, sys, argparse, math, statistics, re
from collections import defaultdict, Counter
from typing import Optional, List, Dict, Any, Tuple

NULLS = {"", "null", "none", "na", "n/a", "nan", "NULL", "None", "NaN"}

DATE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:?\d{2})?)?$")

def sniff_delimiter(sample: str) -> str:
    dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
    return dialect.delimiter

def guess_type(s: str) -> str:
    if s in NULLS:
        return "null"
    if s.lower() in {"true", "false"}:
        return "bool"
    if DATE_RX.match(s):
        return "date"
    try:
        int(s)
        return "int"
    except ValueError:
        pass
    try:
        float(s)
        # Reject values like "1.2.3"
        if re.match(r"^[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?$", s):
            return "float"
    except ValueError:
        pass
    return "str"

def parse_value(s: str, t: str):
    if t == "int":
        return int(s)
    if t == "float":
        return float(s)
    if t == "bool":
        return s.lower() == "true"
    if t == "date":
        return s  # keep as string (ISO-like), avoid timezone parsing
    return s

def promote_type(a: str, b: str) -> str:
    # null < bool < int < float < date < str
    order = {"null":0, "bool":1, "int":2, "float":3, "date":4, "str":5}
    return a if order[a] >= order[b] else b

def read_rows(path: Optional[str], limit: Optional[int]) -> Tuple[List[str], List[List[str]], str]:
    if path:
        with open(path, "r", encoding="utf-8", newline="") as f:
            sample = f.read(8192)
            f.seek(0)
            delim = sniff_delimiter(sample)
            reader = csv.reader(f, delimiter=delim)
            header = next(reader)
            rows = []
            for i, row in enumerate(reader, 1):
                rows.append(row)
                if limit and i >= limit:
                    break
            return header, rows, delim
    else:
        text = sys.stdin.read()
        sample = text[:8192]
        delim = sniff_delimiter(sample) if sample else ","
        reader = csv.reader(text.splitlines(), delimiter=delim)
        header = next(reader)
        rows = []
        for i, row in enumerate(reader, 1):
            rows.append(row)
            if limit and i >= limit:
                break
        return header, rows, delim

def profile(header: List[str], rows: List[List[str]]) -> Dict[str, Any]:
    ncols = len(header)
    cols = [ [] for _ in range(ncols) ]
    for r in rows:
        if len(r) < ncols:
            r = r + [""] * (ncols - len(r))
        elif len(r) > ncols:
            r = r[:ncols]
        for i, v in enumerate(r):
            cols[i].append(v.strip())

    report = {}
    for idx, name in enumerate(header):
        values = cols[idx]
        counts = {"rows": len(values), "nulls": 0}
        type_seen = Counter()
        inferred_type = "null"
        parsed_vals = []
        fails = 0
        distinct = set()
        samples = []

        for v in values:
            t = guess_type(v)
            type_seen[t] += 1
            inferred_type = promote_type(inferred_type, t)
        for v in values:
            if v in NULLS:
                counts["nulls"] += 1
                continue
            distinct.add(v)
            if len(samples) < 5:
                samples.append(v)
            try:
                parsed_vals.append(parse_value(v, inferred_type))
            except Exception:
                fails += 1

        col = {
            "name": name,
            "inferred_type": inferred_type,
            "type_counts": dict(type_seen),
            "rows": counts["rows"],
            "nulls": counts["nulls"],
            "distinct": len(distinct),
            "samples": samples,
            "parse_failures": fails,
        }
        if inferred_type in {"int","float"}:
            num_vals = [float(x) for x in parsed_vals if isinstance(x, (int, float))]
            if num_vals:
                col["min"] = min(num_vals)
                col["max"] = max(num_vals)
                col["mean"] = sum(num_vals)/len(num_vals)
                if len(num_vals) > 1:
                    try:
                        col["stddev"] = statistics.pstdev(num_vals)
                    except statistics.StatisticsError:
                        col["stddev"] = 0.0
            col["zeros"] = sum(1 for x in num_vals if x == 0)
            col["negatives"] = sum(1 for x in num_vals if x < 0)
        report[name] = col
    return report

def to_markdown(header: List[str], delim: str, prof: Dict[str, Any]) -> str:
    lines = []
    lines.append(f"# CSV Profile (delimiter: {repr(delim)})\n")
    lines.append("| Column | Type | Rows | Nulls | Distinct | Min | Max | Mean | Stddev | ParseFails | Samples |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for name in header:
        c = prof[name]
        def fmt(x): 
            if isinstance(x, float):
                return f"{x:.6g}"
            return str(x)
        row = [
            name, c["inferred_type"], c["rows"], c["nulls"], c["distinct"],
            fmt(c.get("min","")), fmt(c.get("max","")), fmt(c.get("mean","")), fmt(c.get("stddev","")),
            c["parse_failures"], ", ".join(c["samples"]),
        ]
        lines.append("| " + " | ".join(map(str,row)) + " |")
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvfile", nargs="?")
    ap.add_argument("--limit", type=int, help="Limit rows processed")
    ap.add_argument("--out", help="Write Markdown report to file")
    args = ap.parse_args()

    header, rows, delim = read_rows(args.csvfile, args.limit)
    prof = profile(header, rows)
    md = to_markdown(header, delim, prof)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"Wrote report to {args.out}")
    else:
        print(md)

if __name__ == "__main__":
    main()
