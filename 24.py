
"""
24.py — Link Checker (threaded) for URL list or a starting page (same-host crawl).
Features:
  - Input: a file of URLs (one per line) OR a single starting URL with --crawl
  - Same-host crawl extracts <a href> links (no external libs), respects robots.txt if present
  - Thread pool, timeout, and status summary
Usage:
  python 24.py check urls.txt --threads 16
  python 24.py crawl https://example.com --threads 8 --max 200
"""
import argparse, threading, queue, urllib.request, urllib.parse, urllib.error, re, time
from html.parser import HTMLParser
from urllib.robotparser import RobotFileParser
from pathlib import Path

class LinkExtractor(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.links = set()
    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a": return
        href = None
        for k, v in attrs:
            if k.lower() == "href":
                href = v; break
        if href:
            url = urllib.parse.urljoin(self.base, href)
            self.links.add(url)

def fetch(url: str, timeout: int = 10):
    req = urllib.request.Request(url, method="GET", headers={"User-Agent":"LinkChecker/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.getheader("Content-Type",""), resp.read(1024)

def check_urls(urls, threads: int = 8, timeout: int = 10):
    q = queue.Queue()
    for u in urls: q.put(u)
    results = {}
    lock = threading.Lock()

    def worker():
        while True:
            try:
                u = q.get_nowait()
            except queue.Empty:
                return
            try:
                status, ctype, _ = fetch(u, timeout)
                ok = 200 <= status < 400
            except Exception as e:
                status, ctype, ok = None, "", False
            with lock:
                results[u] = {"ok": ok, "status": status, "content_type": ctype}
            q.task_done()

    threads_list = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, threads))]
    for t in threads_list: t.start()
    for t in threads_list: t.join()
    return results

def crawl(start_url: str, max_pages: int = 200, threads: int = 8, timeout: int = 10):
    parsed = urllib.parse.urlparse(start_url)
    base_host = parsed.netloc
    rb = RobotFileParser()
    try:
        rb.set_url(f"{parsed.scheme}://{base_host}/robots.txt")
        rb.read()
    except Exception:
        rb = None

    seen = set([start_url])
    frontier = [start_url]
    collected = []

    while frontier and len(seen) < max_pages:
        url = frontier.pop()
        try:
            status, ctype, body = fetch(url, timeout)
            collected.append(url)
            if rb and not rb.can_fetch("LinkChecker/0.1", url):
                continue
            if ctype.startswith("text/html"):
                parser = LinkExtractor(url)
                try:
                    parser.feed(body.decode("utf-8", errors="ignore"))
                    for u in parser.links:
                        p = urllib.parse.urlparse(u)
                        if p.netloc == base_host and u not in seen:
                            seen.add(u)
                            frontier.append(u)
                except Exception:
                    pass
        except Exception:
            pass

    return check_urls(collected, threads=threads, timeout=timeout)

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check")
    p_check.add_argument("file")
    p_check.add_argument("--threads", type=int, default=8)
    p_check.add_argument("--timeout", type=int, default=10)

    p_crawl = sub.add_parser("crawl")
    p_crawl.add_argument("url")
    p_crawl.add_argument("--threads", type=int, default=8)
    p_crawl.add_argument("--max", type=int, default=200)
    p_crawl.add_argument("--timeout", type=int, default=10)

    args = ap.parse_args()
    if args.cmd == "check":
        urls = [u.strip() for u in Path(args.file).read_text(encoding="utf-8").splitlines() if u.strip()]
        res = check_urls(urls, threads=args.threads, timeout=args.timeout)
    else:
        res = crawl(args.url, max_pages=args.max, threads=args.threads, timeout=args.timeout)

    import json
    print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()
