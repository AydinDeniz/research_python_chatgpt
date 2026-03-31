
"""
90.py — pqueue: JSONL-driven priority job queue with retries and concurrency
Features:
  - Read jobs from a JSONL file: {"id":"job1","cmd":"echo hi","priority":10,"retries":2,"delay":0.5}
  - Prioritize by higher 'priority' first; ties FIFO; run with N worker threads
  - Retry with exponential backoff; capture stdout/stderr to files if specified
  - Emits a summary JSON with per-job status, attempts, and durations
Usage:
  python 90.py jobs.jsonl --workers 4 --out summary.json
"""
import argparse, json, queue, subprocess, threading, time, os
from dataclasses import dataclass, field
from pathlib import Path

@dataclass(order=True)
class PQItem:
    sort_index: int
    priority: int = field(compare=False)
    seq: int = field(compare=False)
    job: dict = field(compare=False)

def load_jobs(path: Path):
    jobs = []
    seq = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip(): continue
        job = json.loads(line)
        job.setdefault("priority", 0)
        job.setdefault("retries", 0)
        job.setdefault("delay", 0.0)
        # sort_index negative priority to make higher go first; sequence to preserve order
        jobs.append(PQItem(sort_index=-(job["priority"]), priority=job["priority"], seq=seq, job=job))
        seq += 1
    return jobs

def worker(name, pq, results, lock):
    while True:
        try:
            item = pq.get(timeout=0.2)
        except queue.Empty:
            return
        job = item.job
        jid = job.get("id") or f"job-{item.seq}"
        cmd = job["cmd"]
        retries = int(job.get("retries", 0))
        delay = float(job.get("delay", 0))
        out_file = job.get("stdout")
        err_file = job.get("stderr")
        attempts = 0; ok = False; duration = 0.0; rc = None
        while True:
            attempts += 1
            t0 = time.perf_counter()
            try:
                proc = subprocess.run(cmd, shell=True, capture_output=True, text=True)
                rc = proc.returncode
                ok = (rc == 0)
                duration = time.perf_counter() - t0
                if out_file:
                    Path(out_file).open("a", encoding="utf-8").write(proc.stdout)
                if err_file:
                    Path(err_file).open("a", encoding="utf-8").write(proc.stderr)
                if ok:
                    break
            except Exception as e:
                rc = -1; ok = False; duration = time.perf_counter() - t0
            if attempts > retries + 1:
                break
            time.sleep(delay * (2 ** (attempts-1)))
        with lock:
            results.append({"id": jid, "cmd": cmd, "ok": ok, "returncode": rc, "attempts": attempts, "duration": round(duration, 4)})
        pq.task_done()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out")
    args = ap.parse_args()
    jobs = load_jobs(Path(args.jsonl))
    pq = queue.PriorityQueue()
    for it in jobs:
        pq.put(it)
    results = []
    lock = threading.Lock()
    threads = [threading.Thread(target=worker, args=(f"W{i+1}", pq, results, lock), daemon=True) for i in range(max(1, args.workers))]
    for t in threads: t.start()
    for t in threads: t.join()
    summary = {"total": len(results), "ok": sum(1 for r in results if r["ok"]), "failed": [r for r in results if not r["ok"]], "results": results}
    if args.out:
        Path(args.out).write_text(json.dumps(summary, indent=2), encoding="utf-8"); print(f"Wrote {args.out}")
    else:
        print(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
