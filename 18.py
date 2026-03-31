
"""
18.py — Web Server Log Analyzer (Common/Combined formats).
Features:
  - Parses Apache/Nginx common/combined log formats
  - Reports totals, requests/sec (approx), status histogram, top IPs, top paths
  - Optional regex filter for path, time window
  - Outputs Markdown summary
Usage:
  python 18.py access.log --format combined --top 20 --out report.md
"""
import re, argparse, time
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from typing import Iterable, Optional

COMMON = r'(?P<ip>\S+) \S+ \S+ \[(?P<ts>[^\]]+)\] "(?P<method>\S+) (?P<path>\S+) (?P<proto>[^"]+)" (?P<status>\d{3}) (?P<size>\S+)'
COMBINED = COMMON + r' "(?P<referer>[^"]*)" "(?P<ua>[^"]*)"'

def parse_time(s: str) -> datetime:
    # e.g., 10/Oct/2000:13:55:36 -0700
    dt = datetime.strptime(s[:-6], "%d/%b/%Y:%H:%M:%S ")
    sign = 1 if s[-5] == '+' else -1
    hh = int(s[-5:-2]); mm = int(s[-2:])
    return dt.replace(tzinfo=timezone(timedelta(hours=sign*hh, minutes=sign*mm)))

def analyze(lines: Iterable[str], rx: re.Pattern, topn: int, path_filter: Optional[re.Pattern], start: Optional[datetime], end: Optional[datetime]) -> str:
    total = 0
    statuses = Counter()
    methods = Counter()
    ips = Counter()
    paths = Counter()
    first_ts = None
    last_ts = None
    for line in lines:
        m = rx.search(line)
        if not m:
            continue
        gd = m.groupdict()
        ts = parse_time(gd["ts"])
        if start and ts < start: 
            continue
        if end and ts > end:
            continue
        p = gd["path"]
        if path_filter and not path_filter.search(p):
            continue
        total += 1
        statuses[gd["status"]] += 1
        methods[gd["method"]] += 1
        ips[gd["ip"]] += 1
        # Normalize path without query string
        p_clean = p.split("?",1)[0]
        paths[p_clean] += 1
        first_ts = ts if first_ts is None or ts < first_ts else first_ts
        last_ts = ts if last_ts is None or ts > last_ts else last_ts

    lines_out = []
    lines_out.append("# Log Summary\n")
    if total == 0:
        lines_out.append("No matching entries.\n")
        return "\n".join(lines_out)
    dur = (last_ts - first_ts).total_seconds() or 1
    rps = total / dur
    lines_out.append(f"- Total requests: **{total}**")
    lines_out.append(f"- Window: {first_ts.isoformat()} — {last_ts.isoformat()}")
    lines_out.append(f"- Approx throughput: **{rps:.3f} req/s**\n")

    def table(title, counter):
        ls = [f"\n## {title}", "\n| Item | Count |", "|---|---:|"]
        for item, cnt in counter.most_common(topn):
            ls.append(f"| {item} | {cnt} |")
        return "\n".join(ls)

    lines_out.append(table("HTTP Status Codes", statuses))
    lines_out.append(table("HTTP Methods", methods))
    lines_out.append(table("Top IPs", ips))
    lines_out.append(table("Top Paths", paths))
    return "\n".join(lines_out) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logfile")
    ap.add_argument("--format", choices=["common","combined"], default="combined")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--path-re", help="Regex filter for path")
    ap.add_argument("--start", help="Start time 'YYYY-MM-DDTHH:MM:SS' (UTC)")
    ap.add_argument("--end", help="End time 'YYYY-MM-DDTHH:MM:SS' (UTC)")
    ap.add_argument("--out", help="Write Markdown to file")
    args = ap.parse_args()

    rx = re.compile(COMBINED if args.format == "combined" else COMMON)
    path_filter = re.compile(args.path_re) if args.path_re else None
    start = datetime.fromisoformat(args.start).replace(tzinfo=timezone.utc) if args.start else None
    end = datetime.fromisoformat(args.end).replace(tzinfo=timezone.utc) if args.end else None

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as f:
        md = analyze(f, rx, args.top, path_filter, start, end)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(md)

if __name__ == "__main__":
    main()
