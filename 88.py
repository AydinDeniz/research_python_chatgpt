
"""
88.py — sqlite-migrate: Apply .sql migrations with tracking table and rollback
Features:
  - Looks for migrations in a directory (e.g., 001_init.sql, 002_add_table.sql)
  - Tracks applied migrations in sqlite table 'schema_migrations' (version TEXT, ts INTEGER)
  - Commands: up (apply pending), down N (rollback N), status (list applied/pending), run FILE.sql
  - Transactions per migration; prints timing; pragma foreign_keys=on
Usage:
  python 88.py my.db --dir migrations up
  python 88.py my.db --dir migrations status
  python 88.py my.db run custom.sql
"""
import argparse, os, sqlite3, time
from pathlib import Path

def ensure_table(conn):
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, ts INTEGER NOT NULL)")

def list_migrations(dirp: Path):
    files = [p for p in dirp.iterdir() if p.suffix.lower() == ".sql"]
    files.sort(key=lambda p: p.name)
    return files

def applied_set(conn):
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {r[0] for r in rows}

def apply_migration(conn, path: Path):
    sql = path.read_text(encoding="utf-8")
    t0 = time.perf_counter()
    with conn:
        conn.executescript(sql)
        conn.execute("INSERT INTO schema_migrations(version, ts) VALUES (?, strftime('%s','now'))", (path.name,))
    dt = time.perf_counter() - t0
    print(f"APPLIED {path.name} in {dt:.2f}s")

def rollback_migration(conn, path: Path):
    # expects -- down script blocks separated by lines: -- down
    sql = path.read_text(encoding="utf-8")
    parts = sql.split("\n-- down\n")
    if len(parts) < 2:
        raise SystemExit(f"No '-- down' section in {path.name} for rollback")
    down_sql = parts[-1]
    t0 = time.perf_counter()
    with conn:
        conn.executescript(down_sql)
        conn.execute("DELETE FROM schema_migrations WHERE version=?", (path.name,))
    dt = time.perf_counter() - t0
    print(f"ROLLED BACK {path.name} in {dt:.2f}s")

def cmd_status(conn, dirp: Path):
    ensure_table(conn)
    aps = applied_set(conn)
    allm = list_migrations(dirp)
    for p in allm:
        mark = "[x]" if p.name in aps else "[ ]"
        print(f"{mark} {p.name}")

def cmd_up(conn, dirp: Path):
    ensure_table(conn)
    aps = applied_set(conn)
    for p in list_migrations(dirp):
        if p.name in aps: continue
        apply_migration(conn, p)

def cmd_down(conn, dirp: Path, n: int):
    ensure_table(conn)
    rows = conn.execute("SELECT version FROM schema_migrations ORDER BY version DESC").fetchall()
    to_rollback = [r[0] for r in rows[:n]]
    if not to_rollback:
        print("Nothing to rollback."); return
    names = {p.name: p for p in list_migrations(dirp)}
    for ver in to_rollback:
        rollback_migration(conn, names[ver])

def cmd_run(conn, file_sql: Path):
    sql = file_sql.read_text(encoding="utf-8")
    t0 = time.perf_counter()
    with conn:
        conn.executescript(sql)
    print(f"RAN {file_sql} in {time.perf_counter()-t0:.2f}s")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db")
    ap.add_argument("--dir", default="migrations")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("up")
    p_down = sub.add_parser("down"); p_down.add_argument("n", type=int)
    p_run = sub.add_parser("run"); p_run.add_argument("file")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    dirp = Path(args.dir)
    if args.cmd == "status":
        cmd_status(conn, dirp)
    elif args.cmd == "up":
        cmd_up(conn, dirp)
    elif args.cmd == "down":
        cmd_down(conn, dirp, args.n)
    else:
        cmd_run(conn, Path(args.file))
    conn.close()

if __name__ == "__main__":
    main()
