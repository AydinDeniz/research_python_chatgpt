
"""
33.py — SQLite Task Queue with Visibility Timeout (enqueue/reserve/ack/fail/worker)
Features:
  - Durable queue in a single SQLite file
  - reserve: claims next available job for N seconds (visibility timeout); supports priorities
  - ack: marks success; fail: increments attempts and releases job (with backoff)
  - worker: runs a shell command template on payloads
Usage:
  python 33.py init queue.db
  python 33.py enqueue queue.db '{"task":"email","to":"a@b.com"}' --priority 5
  python 33.py worker queue.db "echo Processing {payload}" --vt 30 --max 100
"""
import argparse, json, os, shlex, sqlite3, subprocess, time
from pathlib import Path
from typing import Optional

DDL = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enqueued_at REAL NOT NULL,
    available_at REAL NOT NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_available ON jobs(available_at, priority);
"""

def connect(db: Path):
    conn = sqlite3.connect(str(db))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=2000;")
    conn.executescript(DDL)
    return conn

def now() -> float:
    return time.time()

def cmd_init(db: Path):
    connect(db).close()
    print(f"Initialized {db}")

def cmd_enqueue(db: Path, payload: str, priority: int):
    conn = connect(db)
    with conn:
        conn.execute("INSERT INTO jobs(enqueued_at, available_at, priority, payload) VALUES (?,?,?,?)",
                     (now(), now(), priority, payload))
    conn.close()
    print("OK")

def cmd_reserve(db: Path, vt: int) -> Optional[dict]:
    conn = connect(db)
    cur = conn.cursor()
    with conn:
        cur.execute("""
            SELECT id, payload FROM jobs
            WHERE available_at <= ?
            ORDER BY priority DESC, enqueued_at ASC
            LIMIT 1
        """, (now(),))
        row = cur.fetchone()
        if not row:
            conn.close()
            return None
        jid, payload = row
        cur.execute("UPDATE jobs SET available_at=?, attempts=attempts+1 WHERE id=?", (now()+vt, jid))
    conn.close()
    return {"id": jid, "payload": payload}

def cmd_ack(db: Path, jid: int):
    conn = connect(db)
    with conn:
        conn.execute("DELETE FROM jobs WHERE id=?", (jid,))
    conn.close()
    print("ACKED", jid)

def cmd_fail(db: Path, jid: int, backoff: int):
    conn = connect(db)
    with conn:
        cur = conn.execute("SELECT attempts FROM jobs WHERE id=?", (jid,))
        row = cur.fetchone()
        if not row:
            print("Missing job", jid)
        else:
            attempts = row[0]
            delay = backoff * (2 ** (attempts-1))
            conn.execute("UPDATE jobs SET available_at=? WHERE id=?", (now()+delay, jid))
            print("RELEASED", jid, "delay", delay)
    conn.close()

def cmd_worker(db: Path, template: str, vt: int, max_jobs: int):
    processed = 0
    while processed < max_jobs or max_jobs == 0:
        job = cmd_reserve(db, vt)
        if not job:
            time.sleep(0.5)
            continue
        jid = job["id"]
        payload = job["payload"]
        cmd = template.format(payload=payload, id=jid)
        try:
            rc = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=vt)
            if rc.returncode == 0:
                cmd_ack(db, jid)
            else:
                cmd_fail(db, jid, backoff=5)
            print(rc.stdout.strip())
            if rc.stderr:
                print(rc.stderr.strip())
        except Exception as e:
            print("Worker error:", e)
            cmd_fail(db, jid, backoff=5)
        processed += 1

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init"); p_init.add_argument("db")
    p_enq = sub.add_parser("enqueue"); p_enq.add_argument("db"); p_enq.add_argument("payload"); p_enq.add_argument("--priority", type=int, default=0)
    p_res = sub.add_parser("reserve"); p_res.add_argument("db"); p_res.add_argument("--vt", type=int, default=30)
    p_ack = sub.add_parser("ack"); p_ack.add_argument("db"); p_ack.add_argument("id", type=int)
    p_fail = sub.add_parser("fail"); p_fail.add_argument("db"); p_fail.add_argument("id", type=int); p_fail.add_argument("--backoff", type=int, default=5)
    p_worker = sub.add_parser("worker"); p_worker.add_argument("db"); p_worker.add_argument("template"); p_worker.add_argument("--vt", type=int, default=30); p_worker.add_argument("--max", type=int, default=0)

    args = ap.parse_args()
    if args.cmd == "init":
        cmd_init(Path(args.db))
    elif args.cmd == "enqueue":
        cmd_enqueue(Path(args.db), args.payload, args.priority)
    elif args.cmd == "reserve":
        job = cmd_reserve(Path(args.db), args.vt)
        print(json.dumps(job or {}, indent=2))
    elif args.cmd == "ack":
        cmd_ack(Path(args.db), args.id)
    elif args.cmd == "fail":
        cmd_fail(Path(args.db), args.id, args.backoff)
    elif args.cmd == "worker":
        cmd_worker(Path(args.db), args.template, args.vt, args.max)

if __name__ == "__main__":
    main()
