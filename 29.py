
"""
29.py — CSV → SQLite Importer with Type Inference & Indexing
Features:
  - Infers column types (INTEGER, REAL, TEXT) from sample
  - Creates table if missing; optional primary key on a column
  - Batch inserts with transactions; PRAGMA tuning for speed
  - Optional index creation on selected columns
Usage:
  python 29.py data.csv my.db mytable --pk id --index email,created_at --delimiter ","
"""
import argparse, csv, sqlite3, re
from pathlib import Path
from typing import List, Tuple

def guess_type(s: str) -> str:
    s = s.strip()
    if s == "": return "TEXT"
    if re.fullmatch(r"[+-]?\d+", s): return "INTEGER"
    if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?", s): return "REAL"
    return "TEXT"

def infer_types(rows: List[List[str]], header: List[str]) -> List[str]:
    types = ["TEXT"] * len(header)
    for row in rows[:1000]:
        for i, val in enumerate(row):
            t = guess_type(val)
            # promote: INTEGER < REAL < TEXT
            cur = types[i]
            order = {"INTEGER":0,"REAL":1,"TEXT":2}
            if order[t] > order[cur]:
                types[i] = t
    return types

def create_table(conn, table: str, header: List[str], types: List[str], pk: str | None):
    cols = []
    for name, t in zip(header, types):
        if pk and name == pk:
            cols.append(f'"{name}" {t} PRIMARY KEY')
        else:
            cols.append(f'"{name}" {t}')
    sql = f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(cols)});'
    conn.execute(sql)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvfile")
    ap.add_argument("db")
    ap.add_argument("table")
    ap.add_argument("--pk")
    ap.add_argument("--index", help="Comma-separated columns to index")
    ap.add_argument("--delimiter", default=",")
    args = ap.parse_args()

    with open(args.csvfile, "r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f, delimiter=args.delimiter)
        header = next(rdr)
        rows = [row for row in rdr]

    types = infer_types(rows, header)
    conn = sqlite3.connect(args.db)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA temp_store=MEMORY;")

    create_table(conn, args.table, header, types, args.pk)

    q = f'INSERT OR REPLACE INTO "{args.table}" ({", ".join([f'"{h}"' for h in header])}) VALUES ({", ".join(["?"]*len(header))});'
    with conn:
        conn.executemany(q, rows)

    if args.index:
        for col in [c.strip() for c in args.index.split(",") if c.strip()]:
            conn.execute(f'CREATE INDEX IF NOT EXISTS "{args.table}_{col}_idx" ON "{args.table}"("{col}");')

    # simple stats
    cnt = conn.execute(f'SELECT COUNT(*) FROM "{args.table}"').fetchone()[0]
    print(f"Imported {cnt} rows into {args.table}.")
    conn.close()

if __name__ == "__main__":
    main()
