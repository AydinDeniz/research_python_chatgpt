
"""
91.py — httpload: Simple HTTP load tester (stdlib-only)
Features:
  - Concurrent workers using threads
  - Measures latency (p50/p90/p99), throughput (RPS), status code counts, errors
  - Supports method, headers, optional request body (inline or file:PATH), keep-alive, duration or total requests
  - Writes JSON report and optional CSV of per-request samples
Usage:
  python 91.py https://example.org --workers 8 --duration 10 --json out.json --csv samples.csv
  python 91.py https://example.org/api --method POST --body '{"x":1}' --header "Content-Type: application/json" --requests 200
"""
import argparse, json, queue, threading, time, urllib.request, urllib.error, ssl, csv, sys, statistics
from dataclasses import dataclass, field

@dataclass
class Sample:
    ok: bool
    status: int
    t0: float
    dt: float
    bytes: int
    err: str = ""

def parse_headers(hlist):
    out = {}
    for h in hlist or []:
        if ":" not in h:
            raise SystemExit(f"Bad header format: {h}")
        k, v = h.split(":", 1)
        out[k.strip()] = v.strip()
    return out

def read_body(spec: str):
    if spec is None:
        return None
    if spec.startswith("file:"):
        return Path(spec[5:]).read_bytes()
    return spec.encode("utf-8")

def worker(name, url, method, headers, body, verify_tls, jobs, results):
    ctx = None
    if url.lower().startswith("https://"):
        ctx = ssl.create_default_context()
        if not verify_tls:
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
    opener = urllib.request.build_opener()
    while True:
        try:
            kind, payload = jobs.get(timeout=0.2)
        except queue.Empty:
            return
        if kind == "stop":
            return
        # do request
        t0 = time.perf_counter()
        req = urllib.request.Request(url, data=body, method=method, headers=headers)
        try:
            with opener.open(req, context=ctx, timeout=payload.get("timeout", 30)) as resp:
                data = resp.read()
                dt = time.perf_counter() - t0
                results.put(Sample(True, resp.status, t0, dt, len(data)))
        except urllib.error.HTTPError as e:
            dt = time.perf_counter() - t0
            try:
                data = e.read()
                blen = len(data) if data else 0
            except Exception:
                blen = 0
            results.put(Sample(False, e.code, t0, dt, blen, err=str(e)))
        except Exception as e:
            dt = time.perf_counter() - t0
            results.put(Sample(False, 0, t0, dt, 0, err=repr(e)))
        finally:
            jobs.task_done()

def quantiles(arr, qs=(0.5, 0.9, 0.99)):
    if not arr: 
        return [float("nan")]*len(qs)
    a = sorted(arr); n = len(a); out = []
    for q in qs:
        idx = q*(n-1)
        lo = int(idx)
        hi = min(n-1, lo+1)
        frac = idx - lo
        out.append(a[lo]*(1-frac)+a[hi]*frac if hi>lo else a[lo])
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--method", default="GET")
    ap.add_argument("--header", action="append")
    ap.add_argument("--body")
    ap.add_argument("--verify-tls", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--duration", type=int, help="Seconds to run (alternatively, use --requests)")
    ap.add_argument("--requests", type=int, help="Total number of requests to send")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--json")
    ap.add_argument("--csv")
    args = ap.parse_args()

    headers = parse_headers(args.header)
    body = read_body(args.body)
    jobs = queue.Queue()
    results = queue.Queue()

    # schedule
    if args.duration:
        end = time.perf_counter() + args.duration
        def feeder():
            while time.perf_counter() < end:
                jobs.put(("go", {"timeout": args.timeout}))
            for _ in range(args.workers):
                jobs.put(("stop", {}))
        threading.Thread(target=feeder, daemon=True).start()
    else:
        total = args.requests or 1
        for _ in range(total):
            jobs.put(("go", {"timeout": args.timeout}))
        for _ in range(args.workers):
            jobs.put(("stop", {}))

    threads = []
    for i in range(max(1, args.workers)):
        t = threading.Thread(target=worker, args=(f"W{i+1}", args.url, args.method.upper(), headers, body, args.verify_tls, jobs, results), daemon=True)
        t.start(); threads.append(t)

    # collect
    done = 0; samples = []
    start_ts = time.perf_counter()
    for t in threads:
        t.join()
    while not results.empty():
        samples.append(results.get())

    elapsed = time.perf_counter() - start_ts
    lats = [s.dt for s in samples]
    p50, p90, p99 = quantiles(lats)
    ok = sum(1 for s in samples if s.ok)
    status_counts = {}
    for s in samples:
        status_counts[str(s.status)] = status_counts.get(str(s.status), 0) + 1
    report = {
        "url": args.url,
        "method": args.method.upper(),
        "workers": args.workers,
        "requests": len(samples),
        "elapsed_seconds": round(elapsed, 4),
        "rps": round((len(samples)/elapsed) if elapsed>0 else 0.0, 2),
        "ok": ok,
        "errors": len(samples)-ok,
        "latency_ms": {
            "avg": round((sum(lats)/len(lats))*1000, 2) if lats else float("nan"),
            "p50": round((p50 or 0)*1000, 2) if lats else float("nan"),
            "p90": round((p90 or 0)*1000, 2) if lats else float("nan"),
            "p99": round((p99 or 0)*1000, 2) if lats else float("nan"),
        },
        "status_counts": status_counts,
        "bytes_total": sum(s.bytes for s in samples),
    }
    print(json.dumps(report, indent=2))

    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Wrote {args.json}")
    if args.csv:
        with open(args.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f); w.writerow(["ok","status","t0","latency_s","bytes","error"])
            for s in samples:
                w.writerow([int(s.ok), s.status, f"{s.t0:.6f}", f"{s.dt:.6f}", s.bytes, s.err])
        print(f"Wrote {args.csv}")

if __name__ == "__main__":
    main()
