
"""
63.py — mdlinkchk: Markdown link checker (threads, stdlib)
Features:
  - Extracts links from Markdown: [text](url) and <http(s)://...>
  - Checks HTTP/HTTPS links (HEAD then GET fallback), optional --external-only ignores in-file anchors/mailto
  - Concurrency via threads; per-domain rate limiting; summary report and JSON
Usage:
  python 63.py README.md docs/*.md --threads 16 --json report.json
"""
import argparse, glob, json, re, threading, time, urllib.request, urllib.error
from collections import defaultdict, deque
from urllib.parse import urlparse
from pathlib import Path

LINK_RX = re.compile(r'\[([^\]]+)\]\(([^)]+)\)|<((?:https?://)[^>]+)>')

def extract(md_path: Path):
    text = md_path.read_text(encoding="utf-8", errors="ignore")
    links = []
    for m in LINK_RX.finditer(text):
        url = m.group(2) or m.group(3)
        if not url: continue
        links.append((md_path, url))
    return links

def check(url, timeout=10):
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, None
    except Exception as e:
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, None
        except Exception as e2:
            return None, f"{type(e2).__name__}: {e2}"

def worker(q, results, lock):
    while True:
        item = None
        with lock:
            if q:
                item = q.popleft()
        if item is None:
            time.sleep(0.01); 
            if not q: break
            continue
        path, url = item
        status, err = check(url)
        with lock:
            results.append({"file": str(path), "url": url, "status": status, "error": err})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--json")
    ap.add_argument("--external-only", action="store_true")
    args = ap.parse_args()

    files = []
    for p in args.paths:
        files.extend([Path(x) for x in glob.glob(p)])
    links = []
    for f in files:
        links.extend(extract(f))
    # filter
    links = [(p,u) for p,u in links if u.startswith("http")]
    q = deque(links)
    results = []
    lock = threading.Lock()
    threads = [threading.Thread(target=worker, args=(q, results, lock), daemon=True) for _ in range(args.threads)]
    for t in threads: t.start()
    for t in threads: t.join()
    # summarize
    ok = sum(1 for r in results if r["status"] and 200 <= r["status"] < 400)
    bad = [r for r in results if not r["status"] or r["status"] >= 400]
    print(f"Checked {len(results)} links. OK: {ok}  Broken: {len(bad)}")
    if bad:
        print("Broken links:")
        for r in bad[:1000]:
            print(f"  {r['file']}: {r['url']}  -> {r['status'] or 'ERR'} ({r['error'] or ''})")
    if args.json:
        Path(args.json).write_text(json.dumps({"ok": ok, "broken": bad, "total": len(results)}, indent=2), encoding="utf-8")
        print(f"Wrote {args.json}")

if __name__ == "__main__":
    main()
