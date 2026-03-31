
"""
5.py — Async web fetcher with robots.txt respect, per-host rate limiting, and retries.
Usage:
  python 5.py urls.txt --out outdir --concurrency 10 --delay 0.5 --ua "MyBot/1.0"
"""
import asyncio
import aiohttp
import argparse
import hashlib
import os
import time
from pathlib import Path
from urllib.parse import urlparse
import urllib.robotparser as robotparser

DEFAULT_UA = "FriendlyFetcher/0.1"

class HostLimiter:
    def __init__(self, min_delay: float):
        self.min_delay = min_delay
        self._last = {}
        self._locks = {}

    async def wait(self, host: str):
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            last = self._last.get(host, 0.0)
            to_wait = self.min_delay - (now - last)
            if to_wait > 0:
                await asyncio.sleep(to_wait)
            self._last[host] = time.monotonic()

def sanitize_filename(url: str) -> str:
    h = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    parsed = urlparse(url)
    name = (parsed.path or "/").rstrip("/").split("/")[-1] or "index"
    ext = ".html" if "." not in name else ""
    return f"{name}{ext}-{h}.bin"

async def fetch_one(session: aiohttp.ClientSession, url: str, outdir: Path, limiter: HostLimiter, ua: str, robots_cache: dict, max_retries: int = 3, timeout_s: int = 20):
    parsed = urlparse(url)
    host = parsed.netloc
    robots = robots_cache.get(host)
    if robots is None:
        rp = robotparser.RobotFileParser()
        rp.set_url(f"{parsed.scheme}://{host}/robots.txt")
        try:
            async with session.get(rp.url, timeout=timeout_s) as resp:
                txt = await resp.text()
            rp.parse(txt.splitlines())
        except Exception:
            rp = None  # fail open if robots is unreachable
        robots_cache[host] = rp
    if robots and not robots.can_fetch(ua, url):
        print(f"Disallowed by robots.txt: {url}")
        return

    await limiter.wait(host)

    attempt = 0
    while attempt <= max_retries:
        try:
            async with session.get(url, timeout=timeout_s) as resp:
                data = await resp.read()
                outpath = outdir / sanitize_filename(url)
                outpath.write_bytes(data)
                print(f"{resp.status} {url} -> {outpath.name} ({len(data)} bytes)")
                return
        except Exception as e:
            attempt += 1
            if attempt > max_retries:
                print(f"FAILED {url}: {e}")
            else:
                await asyncio.sleep(min(2 ** attempt, 5))

async def main_async(args):
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    limiter = HostLimiter(args.delay)

    # Load URLs
    urls = [u.strip() for u in Path(args.urls).read_text(encoding="utf-8").splitlines() if u.strip()]
    robots_cache = {}

    timeout = aiohttp.ClientTimeout(total=None)
    headers = {"User-Agent": args.ua or DEFAULT_UA}
    conn = aiohttp.TCPConnector(limit_per_host=args.concurrency)

    async with aiohttp.ClientSession(timeout=timeout, headers=headers, connector=conn) as session:
        sem = asyncio.Semaphore(args.concurrency)

        async def bound_fetch(u):
            async with sem:
                await fetch_one(session, u, outdir, limiter, headers["User-Agent"], robots_cache, args.retries, args.timeout)

        await asyncio.gather(*(bound_fetch(u) for u in urls))

def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", help="File with list of URLs to fetch")
    ap.add_argument("--out", default="out", help="Output directory")
    ap.add_argument("--concurrency", type=int, default=8, help="Max concurrent requests and per-host connector limit")
    ap.add_argument("--delay", type=float, default=0.5, help="Minimum delay per host between requests (seconds)")
    ap.add_argument("--ua", default=DEFAULT_UA, help="User-Agent")
    ap.add_argument("--retries", type=int, default=3, help="Max retries per URL")
    ap.add_argument("--timeout", type=int, default=20, help="Per-request timeout (seconds)")
    return ap.parse_args()

if __name__ == "__main__":
    args = parse_args()
    asyncio.run(main_async(args))
