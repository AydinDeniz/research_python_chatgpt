
"""
57.py — sqlite-migrate: Simple SQL migration runner
Features:
  - Applies *.sql files from a directory in lexicographic order
  - Tracks applied migrations in table schema_migrations (filename, checksum, applied_at)
  - Verifies checksum on already-applied files; --force to reapply changed file
  - --status prints pending/applied, --up applies pending
Usage:
  python 57.py my.db migrations/ --status
  python 57.py my.db migrations/ --up
"""
import argparse, hashlib, os, sqlite3, time
from pathlib import Path

def checksum(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()

def ensure_table(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS schema_migrations(
        filename TEXT PRIMARY KEY,
        checksum TEXT NOT NULL,
        applied_at INTEGER NOT NULL
    )
    """)
    conn.commit()

def status(conn, migdir: Path):
    ensure_table(conn)
    cur = conn.execute("SELECT filename, checksum FROM schema_migrations")
    applied = {row[0]: row[1] for row in cur.fetchall()}
    files = sorted([p for p in migdir.glob("*.sql")])
    pend = []
    bad = []
    for f in files:
        cs = checksum(f)
        if f.name not in applied:
            pend.append((f.name, cs))
        elif applied[f.name] != cs:
            bad.append((f.name, cs, applied[f.name]))
    return files, applied, pend, bad

def apply(conn, migdir: Path, force=False):
    files, applied, pend, bad = status(conn, migdir)
    todo = [name for name,_ in pend] + ([name for name,_,_ in bad] if force else [])
    for f in files:
        if f.name in todo:
            sql = f.read_text(encoding="utf-8")
            with conn:
                conn.executescript(sql)
                conn.execute("INSERT OR REPLACE INTO schema_migrations(filename, checksum, applied_at) VALUES (?,?,?)",
                             (f.name, checksum(f), int(time.time())))
            print("Applied", f.name)
    if not todo:
        print("No migrations to apply.")
    return todo

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db")
    ap.add_argument("dir")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--up", action="store_true")
    ap.add_argument("--force", action="store_true", help="Reapply changed migrations")
    args = ap.parse_args()
    conn = sqlite3.connect(args.db)
    migdir = Path(args.dir)
    if args.status:
        files, applied, pend, bad = status(conn, migdir)
        print("Applied:", len(applied), "Pending:", len(pend), "Changed:", len(bad))
        if pend: 
            print("Pending:"); [print("  ", n) for n,_ in pend]
        if bad:
            print("Changed (checksums differ):"); [print("  ", n, "db:", dbcs, "fs:", fscs) for n,fscs,dbcs in bad]
    if args.up:
        apply(conn, migdir, force=args.force)
    conn.close()

if __name__ == "__main__":
    main()
