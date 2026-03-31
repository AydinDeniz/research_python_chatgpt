
"""
56.py — HTTP Load Tester (stdlib-only)
Features:
  - Fires concurrent HTTP requests for a fixed duration or count
  - Supports method, headers, body, timeout, keep-alive toggle
  - Reports RPS, success rate, status-code breakdown, latency percentiles
  - Simple histogram and per-thread errors
Usage:
  python 56.py https://httpbin.org/get --concurrency 16 --duration 10
  python 56.py https://httpbin.org/post --method POST --data '{"a":1}' --header "Content-Type: application/json" --count 500
"""
import argparse, threading, time, urllib.request, urllib.error, ssl
from collections import defaultdict, deque
from statistics import median

class Counter:
    def __init__(self):
        self.lock = threading.Lock()
        self.n = 0
    def inc(self, k=1):
        with self.lock:
            self.n += k
    def get(self):
        with self.lock:
            return self.n

def parse_headers(hlist):
    headers = {}
    for h in hlist or []:
        if ":" not in h: continue
        k,v = h.split(":",1)
        headers[k.strip()] = v.strip()
    return headers

def percentile(latencies, p):
    if not latencies: return 0.0
    lat = sorted(latencies)
    k = max(0, min(len(lat)-1, int(round((p/100.0)*(len(lat)-1)))))
    return lat[k]

def worker(idx, url, method, data, headers, timeout, stop, results, status_counts, errq, keepalive):
    opener = urllib.request.build_opener()
    # Keep-alive can be toggled by header
    if not keepalive:
        headers["Connection"] = "close"
    req = urllib.request.Request(url=url, method=method, data=data, headers=headers)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE if headers.get("X-Insecure","").lower() == "true" else ssl.CERT_REQUIRED
    while not stop.is_set():
        t0 = time.perf_counter()
        try:
            with opener.open(req, timeout=timeout, context=ctx) as resp:
                resp.read(0)  # don't consume body to keep it light
                code = resp.getcode()
            dt = (time.perf_counter() - t0) * 1000
            results.append(dt)
            status_counts[code] += 1
        except Exception as e:
            dt = (time.perf_counter() - t0) * 1000
            results.append(dt)
            status_counts["ERR"] += 1
            errq.append(f"[{idx}] {type(e).__name__}: {e}")
        if stop.is_set():
            break

def run(url, method, headers, data, concurrency, duration, count, timeout, keepalive):
    start = time.time()
    stop = threading.Event()
    results = []
    results_lock = threading.Lock()
    # Use thread-safe containers
    latencies = []
    status_counts = defaultdict(int)
    errq = deque(maxlen=200)

    def appender():
        while not stop.is_set():
            time.sleep(0.01)

    threads = []
    # Prepare per-thread deques to limit memory
    per_thr = [deque(maxlen=100000) for _ in range(concurrency)]
    def wrap_worker(i):
        def _w():
            # copy headers for each
            h = dict(headers)
            l = per_thr[i]
            opener = urllib.request.build_opener()
            if not keepalive: h["Connection"] = "close"
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE if h.get("X-Insecure","").lower() == "true" else ssl.CERT_REQUIRED
            while not stop.is_set():
                t0 = time.perf_counter()
                try:
                    req = urllib.request.Request(url=url, method=method, data=data, headers=h)
                    with opener.open(req, timeout=timeout, context=ctx) as resp:
                        resp.read(0)
                        code = resp.getcode()
                    dt = (time.perf_counter() - t0) * 1000
                    l.append(dt); status_counts[code] += 1
                except Exception as e:
                    dt = (time.perf_counter() - t0) * 1000
                    l.append(dt); status_counts["ERR"] += 1
                    errq.append(f"[{i}] {type(e).__name__}: {e}")
                if count is not None:
                    # stop when total requests >= count
                    total = sum(len(d) for d in per_thr)
                    if total >= count:
                        stop.set()
                        break
            return
        return _w

    for i in range(concurrency):
        t = threading.Thread(target=wrap_worker(i), daemon=True)
        t.start(); threads.append(t)

    if duration is not None:
        time.sleep(max(0.0, duration))
        stop.set()
    for t in threads:
        t.join()

    # collect
    for d in per_thr:
        latencies.extend(d)
    elapsed = max(0.0001, time.time() - start)
    total = len(latencies)
    ok = sum(v for k,v in status_counts.items() if isinstance(k, int) and 200 <= k < 400)
    rps = total / elapsed
    p50 = percentile(latencies, 50)
    p90 = percentile(latencies, 90)
    p95 = percentile(latencies, 95)
    p99 = percentile(latencies, 99)
    print(f"URL: {url}")
    print(f"Method: {method}  Concurrency: {concurrency}  Duration: {elapsed:.2f}s")
    print(f"Requests: {total}  RPS: {rps:.1f}  Success: {ok/total*100 if total else 0:.1f}%")
    print("Status codes:")
    for k in sorted(status_counts, key=lambda x: (str(x))):
        print(f"  {k}: {status_counts[k]}")
    if latencies:
        print("Latency ms: p50={:.2f} p90={:.2f} p95={:.2f} p99={:.2f} min={:.2f} max={:.2f} median={:.2f}".format(
            p50, p90, p95, p99, min(latencies), max(latencies), median(latencies)
        ))
        # simple histogram
        buckets = [1,5,10,20,50,100,200,500,1000,2000,5000]
        print("Histogram (ms):")
        for i,b in enumerate(buckets):
            lo = 0 if i==0 else buckets[i-1]
            cnt = sum(1 for x in latencies if lo <= x < b)
            print(f"  {lo:>4.0f}-{b:>4.0f}: {cnt}")
        cnt = sum(1 for x in latencies if x >= buckets[-1])
        print(f"  >= {buckets[-1]}: {cnt}")
    if errq:
        print("Errors (up to 200):")
        for e in errq:
            print("  ", e)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--method", default="GET")
    ap.add_argument("--header", action="append", default=[])
    ap.add_argument("--data")
    ap.add_argument("--concurrency", type=int, default=8)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--duration", type=float, help="Seconds to run")
    g.add_argument("--count", type=int, help="Total request count to send")
    ap.add_argument("--timeout", type=float, default=10.0)
    ap.add_argument("--keepalive", action="store_true")
    args = ap.parse_args()

    headers = parse_headers(args.header)
    data = args.data.encode("utf-8") if args.data is not None else None
    run(args.url, args.method.upper(), headers, data, args.concurrency, args.duration, args.count, args.timeout, args.keepalive)

if __name__ == "__main__":
    main()
