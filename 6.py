
"""
6.py — SQLite maintenance tool: WAL checkpoint, VACUUM (or VACUUM INTO), ANALYZE.
Usage:
  python 6.py my.db --backup backup.db
  python 6.py my.db --analyze
"""
import argparse
import sqlite3
import os
from pathlib import Path

def pragma(conn, sql):
    cur = conn.execute(sql)
    return cur.fetchall()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("db", help="Path to SQLite database")
    ap.add_argument("--backup", help="Path to write a compacted backup (uses VACUUM INTO)")
    ap.add_argument("--analyze", action="store_true", help="Run ANALYZE after maintenance")
    ap.add_argument("--wal", action="store_true", help="Ensure WAL mode is enabled before checkpoint")
    args = ap.parse_args()

    db_path = Path(args.db)
    if not db_path.exists():
        raise SystemExit(f"Database not found: {db_path}")

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode")  # warm up

    if args.wal:
        mode = pragma(conn, "PRAGMA journal_mode=WAL")[0][0]
        print(f"Journal mode -> {mode}")

    # Ensure all writes are flushed
    pragma(conn, "PRAGMA wal_checkpoint(FULL)")
    print("WAL checkpoint (FULL) completed.")

    # Try to reduce fragmentation
    if args.backup:
        dest = Path(args.backup)
        # VACUUM INTO requires SQLite 3.27+
        try:
            conn.execute(f"VACUUM INTO '{dest.as_posix()}'")
            print(f"VACUUM INTO -> {dest}")
        except sqlite3.DatabaseError as e:
            print(f"VACUUM INTO failed ({e}); falling back to in-place VACUUM.")
            conn.execute("VACUUM")
    else:
        conn.execute("VACUUM")
        print("VACUUM completed in place.")

    if args.analyze:
        conn.execute("ANALYZE")
        print("ANALYZE done.")

    # Basic stats
    page_count = pragma(conn, "PRAGMA page_count")[0][0]
    page_size = pragma(conn, "PRAGMA page_size")[0][0]
    print(f"Final size: {page_count * page_size} bytes ({page_count} pages, {page_size} bytes/page)")

    conn.close()

if __name__ == "__main__":
    main()
