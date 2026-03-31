
"""
71.py — harstats: Analyze a HAR (HTTP Archive) file
Features:
  - Summarizes total requests, transferred bytes, timings (DNS, connect, SSL, wait, receive)
  - Breakdowns by domain, MIME type, status code
  - Exports top N slowest and largest resources
  - Optional TSV "waterfall" with start offset and duration per request
Usage:
  python 71.py trace.har --json out.json --waterfall wf.tsv --top 20
"""
import argparse, json, math, urllib.parse
from collections import defaultdict, Counter
from pathlib import Path

def safe_float(x):
    try:
        return float(x)
    except Exception:
        return 0.0

def domain_of(url):
    try:
        return urllib.parse.urlparse(url).netloc.lower()
    except Exception:
        return ""

def analyze(har):
    log = har.get("log") or {}
    entries = log.get("entries") or []
    total_bytes = 0
    by_domain = Counter()
    by_mime = Counter()
    by_status = Counter()
    slowest = []
    largest = []
    rows = []
    t0 = None
    for e in entries:
        req = e.get("request", {})
        res = e.get("response", {})
        url = req.get("url","")
        dom = domain_of(url)
        status = int(res.get("status") or 0)
        mime = (res.get("content", {}) or {}).get("mimeType") or ""
        timings = e.get("timings", {}) or {}
        time_ms = safe_float(e.get("time"))
        size = 0
        try:
            size = (res.get("content", {}) or {}).get("size")
            size = int(size if size is not None else 0)
        except Exception:
            size = 0
        started = e.get("startedDateTime")
        # start offset
        off = None
        if started:
            try:
                # naive parse ISO; rely on ms since first entry
                from datetime import datetime, timezone
                dt = datetime.fromisoformat(started.replace("Z","+00:00"))
                if t0 is None:
                    t0 = dt
                off = (dt - t0).total_seconds()*1000.0
            except Exception:
                off = None
        total_bytes += max(0, size)
        by_domain[dom] += 1
        if mime: by_mime[mime.split(";")[0].lower()] += 1
        by_status[status] += 1
        slowest.append((time_ms, url, status, dom, mime))
        largest.append((size, url, status, dom, mime))
        rows.append({
            "url": url,
            "domain": dom,
            "status": status,
            "mime": mime,
            "time_ms": time_ms,
            "dns": safe_float(timings.get("dns")),
            "connect": safe_float(timings.get("connect")),
            "ssl": safe_float(timings.get("ssl")),
            "wait": safe_float(timings.get("wait")),
            "receive": safe_float(timings.get("receive")),
            "send": safe_float(timings.get("send")),
            "start_offset_ms": off,
            "size": size,
        })
    total = len(entries)
    avg_time = (sum(r["time_ms"] for r in rows)/total) if total else 0
    summary = {
        "total_requests": total,
        "total_bytes": total_bytes,
        "avg_time_ms": round(avg_time, 2),
        "by_domain": by_domain.most_common(20),
        "by_mime": by_mime.most_common(20),
        "by_status": sorted(by_status.items()),
    }
    slowest.sort(reverse=True); largest.sort(reverse=True)
    return summary, rows, slowest, largest

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("har")
    ap.add_argument("--json", help="Write JSON summary")
    ap.add_argument("--waterfall", help="Write TSV waterfall (offset_ms\tduration_ms\tstatus\turl)")
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()
    har = json.loads(Path(args.har).read_text(encoding="utf-8", errors="ignore"))
    summary, rows, slowest, largest = analyze(har)
    print(json.dumps(summary, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps({
            "summary": summary,
            "slowest": slowest[:args.top],
            "largest": largest[:args.top],
        }, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {args.json}")
    if args.waterfall:
        lines = ["offset_ms	duration_ms	status	url"]
        for r in sorted([x for x in rows if x["start_offset_ms"] is not None], key=lambda k: k["start_offset_ms"]):
            lines.append(f'{int(r["start_offset_ms"])}	{int(r["time_ms"])}	{r["status"]}	{r["url"]}')
        Path(args.waterfall).write_text("\n".join(lines), encoding="utf-8")
        print(f"Wrote {args.waterfall}")

if __name__ == "__main__":
    main()
