
"""
13.py — SQLite-backed Key-Value Store with TTL and Snapshots
Features:
  - set/get/del keys with optional TTL seconds
  - atomic upsert, increment, list keys by prefix, scan
  - export/import to JSON snapshot file
  - vacuum & stats command
Usage:
  python 13.py init my.db
  python 13.py set my.db user:1 '{"name":"Ada"}' --ttl 300
  python 13.py get my.db user:1
  python 13.py export my.db dump.json
"""
import argparse, json, time, sqlite3
from pathlib import Path
from typing import Optional

DDL = """
CREATE TABLE IF NOT EXISTS kv (
    k TEXT PRIMARY KEY,
    v TEXT NOT NULL,
    expires_at REAL
);
CREATE INDEX IF NOT EXISTS idx_kv_expires ON kv(expires_at);
"""

def connect(db: Path):
    conn = sqlite3.connect(str(db))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(DDL)
    return conn

def now():
    return time.time()

def gc(conn):
    conn.execute("DELETE FROM kv WHERE expires_at IS NOT NULL AND expires_at <= ?", (now(),))
    conn.commit()

def cmd_init(db: Path):
    connect(db).close()
    print(f"Initialized {db}")

def cmd_set(db: Path, key: str, value: str, ttl: Optional[int]):
    conn = connect(db)
    exp = None if ttl is None else now() + ttl
    conn.execute("INSERT INTO kv(k,v,expires_at) VALUES(?,?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v, expires_at=excluded.expires_at", (key, value, exp))
    conn.commit()
    conn.close()
    print("OK")

def cmd_get(db: Path, key: str):
    conn = connect(db)
    gc(conn)
    row = conn.execute("SELECT v,expires_at FROM kv WHERE k=?", (key,)).fetchone()
    if not row:
        print("NOT_FOUND")
    else:
        v, exp = row
        print(v)
    conn.close()

def cmd_del(db: Path, key: str):
    conn = connect(db)
    conn.execute("DELETE FROM kv WHERE k=?", (key,))
    conn.commit()
    conn.close()
    print("OK")

def cmd_incr(db: Path, key: str, delta: int):
    conn = connect(db)
    cur = conn.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
    val = 0
    if cur:
        try:
            val = int(json.loads(cur[0]))
        except Exception:
            val = int(cur[0])
    val += delta
    conn.execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=?", (key, json.dumps(val), json.dumps(val)))
    conn.commit()
    conn.close()
    print(val)

def cmd_list(db: Path, prefix: str):
    conn = connect(db)
    rows = conn.execute("SELECT k FROM kv WHERE k LIKE ? ORDER BY k LIMIT 1000", (prefix + "%",)).fetchall()
    for (k,) in rows:
        print(k)
    conn.close()

def cmd_scan(db: Path, limit: int):
    conn = connect(db)
    gc(conn)
    rows = conn.execute("SELECT k,v,COALESCE(expires_at,0) FROM kv ORDER BY k LIMIT ?", (limit,)).fetchall()
    for k,v,exp in rows:
        print(json.dumps({"k":k, "v":v, "expires_at":exp}))
    conn.close()

def cmd_export(db: Path, out: Path):
    conn = connect(db)
    gc(conn)
    rows = conn.execute("SELECT k,v,expires_at FROM kv").fetchall()
    obj = [{"k":k,"v":v,"expires_at":exp} for k,v,exp in rows]
    out.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    conn.close()
    print(f"Wrote {out} ({len(obj)} records)")

def cmd_import(db: Path, src: Path, replace: bool):
    conn = connect(db)
    data = json.loads(src.read_text(encoding="utf-8"))
    with conn:
        if replace:
            conn.execute("DELETE FROM kv")
        for it in data:
            conn.execute("INSERT OR REPLACE INTO kv(k,v,expires_at) VALUES(?,?,?)", (it["k"], it["v"], it.get("expires_at")))
    conn.close()
    print(f"Imported {len(data)} records from {src}")

def cmd_stats(db: Path):
    conn = connect(db)
    gc(conn)
    count = conn.execute("SELECT COUNT(*) FROM kv").fetchone()[0]
    expiring = conn.execute("SELECT COUNT(*) FROM kv WHERE expires_at IS NOT NULL").fetchone()[0]
    import json as _json
    print(_json.dumps({"keys": count, "expiring": expiring}))
    conn.close()

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init")
    p_init.add_argument("db")

    p_set = sub.add_parser("set")
    p_set.add_argument("db"); p_set.add_argument("key"); p_set.add_argument("value")
    p_set.add_argument("--ttl", type=int)

    p_get = sub.add_parser("get"); p_get.add_argument("db"); p_get.add_argument("key")
    p_del = sub.add_parser("del"); p_del.add_argument("db"); p_del.add_argument("key")
    p_incr = sub.add_parser("incr"); p_incr.add_argument("db"); p_incr.add_argument("key"); p_incr.add_argument("--by", type=int, default=1)
    p_list = sub.add_parser("list"); p_list.add_argument("db"); p_list.add_argument("prefix")
    p_scan = sub.add_parser("scan"); p_scan.add_argument("db"); p_scan.add_argument("--limit", type=int, default=100)

    p_export = sub.add_parser("export"); p_export.add_argument("db"); p_export.add_argument("out")
    p_import = sub.add_parser("import"); p_import.add_argument("db"); p_import.add_argument("src"); p_import.add_argument("--replace", action="store_true")
    p_stats = sub.add_parser("stats"); p_stats.add_argument("db")

    args = ap.parse_args()
    cmd = args.cmd
    if cmd == "init":
        cmd_init(Path(args.db))
    elif cmd == "set":
        cmd_set(Path(args.db), args.key, args.value, args.ttl)
    elif cmd == "get":
        cmd_get(Path(args.db), args.key)
    elif cmd == "del":
        cmd_del(Path(args.db), args.key)
    elif cmd == "incr":
        cmd_incr(Path(args.db), args.key, args.by)
    elif cmd == "list":
        cmd_list(Path(args.db), args.prefix)
    elif cmd == "scan":
        cmd_scan(Path(args.db), args.limit)
    elif cmd == "export":
        cmd_export(Path(args.db), Path(args.out))
    elif cmd == "import":
        cmd_import(Path(args.db), Path(args.src), args.replace)
    elif cmd == "stats":
        cmd_stats(Path(args.db))

if __name__ == "__main__":
    main()
