
"""
65.py — tcp-scan: Simple concurrent TCP port scanner with banner grab
Features:
  - Scan a single host or a list from file; ports as list/range (e.g., 22,80,443 or 1-1024)
  - Concurrency with threads; per-host timeout; optional banner (send and read)
  - CSV/JSON output options
Usage:
  python 65.py 192.168.1.10 --ports 1-1024 --threads 200 --timeout 0.3 --json out.json
  python 65.py hosts.txt --ports 22,80,443 --from-file --banner "HEAD / HTTP/1.0\r\n\r\n"
"""
import argparse, json, socket, threading, time
from collections import deque
from pathlib import Path

def parse_ports(spec: str):
    ports = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a,b = part.split("-",1)
            ports.update(range(int(a), int(b)+1))
        else:
            ports.add(int(part))
    return sorted(p for p in ports if 1 <= p <= 65535)

def scan(host, port, timeout, banner=None):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    t0 = time.perf_counter()
    try:
        s.connect((host, port))
        elapsed = (time.perf_counter() - t0) * 1000
        resp = ""
        if banner:
            try:
                s.sendall(banner.encode("utf-8"))
                s.settimeout(0.5)
                data = s.recv(256)
                resp = data.decode("utf-8", errors="ignore")
            except Exception:
                pass
        s.close()
        return True, elapsed, resp
    except Exception:
        try: s.close()
        except Exception: pass
        return False, None, ""

def worker(q, results, lock, timeout, banner):
    while True:
        with lock:
            if not q: break
            host, port = q.popleft()
        ok, ms, resp = scan(host, port, timeout, banner)
        with lock:
            results.append({"host": host, "port": port, "open": ok, "latency_ms": ms, "banner": resp})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="Hostname/IP or a file with one host per line (use --from-file)")
    ap.add_argument("--from-file", action="store_true")
    ap.add_argument("--ports", required=True, help="e.g., 22,80,443 or 1-1024")
    ap.add_argument("--threads", type=int, default=200)
    ap.add_argument("--timeout", type=float, default=0.5)
    ap.add_argument("--banner")
    ap.add_argument("--json")
    ap.add_argument("--csv")
    args = ap.parse_args()

    hosts = []
    if args.from_file:
        hosts = [line.strip() for line in Path(args.target).read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        hosts = [args.target]
    ports = parse_ports(args.ports)
    tasks = deque((h, p) for h in hosts for p in ports)
    results = []
    lock = threading.Lock()
    threads = [threading.Thread(target=worker, args=(tasks, results, lock, args.timeout, args.banner), daemon=True) for _ in range(args.threads)]
    for t in threads: t.start()
    for t in threads: t.join()
    open_ports = [r for r in results if r["open"]]
    print(f"Scanned {len(hosts)} host(s), {len(ports)} ports each -> open: {len(open_ports)}")
    for r in sorted(open_ports, key=lambda x: (x["host"], x["port"]))[:1000]:
        ms = f"{r['latency_ms']:.1f}ms" if r["latency_ms"] is not None else ""
        print(f"{r['host']}:{r['port']} open {ms} {('['+r['banner'][:60]+']') if r['banner'] else ''}")
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"Wrote {args.json}")
    if args.csv:
        import csv
        with open(args.csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["host","port","open","latency_ms","banner"])
            for r in results:
                w.writerow([r["host"], r["port"], int(r["open"]), r["latency_ms"] or "", r["banner"]])
        print(f"Wrote {args.csv}")

if __name__ == "__main__":
    main()
