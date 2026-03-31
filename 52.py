
"""
52.py — Filesystem Queue (FSQ) with Worker
Features:
  - Queue implemented via directories: queue/{pending,processing,done,failed}
  - Enqueue JSON payloads; reserve moves a file from pending→processing
  - Worker executes a shell command template with {path} (payload file) and {id}
  - Visibility timeout simulation via mtime check and --reclaim to requeue stale processing jobs
Usage:
  python 52.py init q
  python 52.py enqueue q '{"task":"hello"}'
  python 52.py worker q "echo running {id} && cat {path}" --vt 60
  python 52.py reclaim q --older 120
"""
import argparse, json, os, time, uuid, shlex, subprocess
from pathlib import Path

def qpaths(root: Path):
    return {
        "root": root,
        "pending": root/"pending",
        "processing": root/"processing",
        "done": root/"done",
        "failed": root/"failed",
    }

def cmd_init(root: Path):
    for p in qpaths(root).values():
        p.mkdir(parents=True, exist_ok=True)
    print(f"Initialized queue at {root}")

def cmd_enqueue(root: Path, payload: str):
    q = qpaths(root)
    jid = f"{int(time.time())}-{uuid.uuid4().hex}"
    path = q["pending"]/f"{jid}.json"
    path.write_text(payload, encoding="utf-8")
    print(path.name)

def reserve(q, vt: int):
    for p in sorted(q["pending"].glob("*.json")):
        try:
            dest = q["processing"]/p.name
            p.replace(dest)
            # set mtime as deadline
            os.utime(dest, (time.time(), time.time()+vt))
            return dest
        except Exception:
            continue
    return None

def ack(q, jobfile: Path, success: bool):
    dest = (q["done"] if success else q["failed"])/jobfile.name
    jobfile.replace(dest)
    return dest

def reclaim(q, older: int):
    now = time.time()
    n = 0
    for f in q["processing"].glob("*.json"):
        try:
            mtime = f.stat().st_mtime
            if mtime < now - older:
                f.replace(q["pending"]/f.name); n += 1
        except Exception:
            pass
    print(f"Reclaimed {n} jobs")

def worker(root: Path, template: str, vt: int, max_jobs: int):
    q = qpaths(root)
    done = 0
    while max_jobs == 0 or done < max_jobs:
        job = reserve(q, vt)
        if not job:
            time.sleep(0.5)
            continue
        jid = job.stem
        try:
            cmd = template.format(path=str(job), id=jid)
            rc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=vt)
            success = rc.returncode == 0
            dest = ack(q, job, success)
            print(f"{jid} -> {dest.name} (rc={rc.returncode})")
            if rc.stdout: print(rc.stdout.strip())
            if rc.stderr: print(rc.stderr.strip())
        except Exception as e:
            try:
                ack(q, job, False)
            except Exception:
                pass
            print(f"{jid} failed: {e}")
        done += 1

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p0 = sub.add_parser("init"); p0.add_argument("root")
    p1 = sub.add_parser("enqueue"); p1.add_argument("root"); p1.add_argument("payload")
    p2 = sub.add_parser("worker"); p2.add_argument("root"); p2.add_argument("template"); p2.add_argument("--vt", type=int, default=60); p2.add_argument("--max", type=int, default=0)
    p3 = sub.add_parser("reclaim"); p3.add_argument("root"); p3.add_argument("--older", type=int, default=120)
    args = ap.parse_args()
    root = Path(args.root)
    if args.cmd == "init":
        cmd_init(root)
    elif args.cmd == "enqueue":
        cmd_enqueue(root, args.payload)
    elif args.cmd == "worker":
        worker(root, args.template, args.vt, args.max)
    elif args.cmd == "reclaim":
        reclaim(qpaths(root), args.older)

if __name__ == "__main__":
    main()
