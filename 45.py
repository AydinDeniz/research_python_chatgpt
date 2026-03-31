
"""
45.py — csvsql: Run SQL over one or more CSVs via SQLite (no external deps)
Features:
  - Loads CSVs as tables into an in-memory SQLite DB (table name = filename stem)
  - Type inference (INTEGER/REAL/TEXT) from sample rows
  - Execute --sql "SELECT ..." and write results as CSV or JSON
  - Optional: --save db.sqlite to persist database
Usage:
  python 45.py data1.csv data2.csv --sql "SELECT * FROM data1 JOIN data2 USING(id)" -o out.csv
"""
import argparse, csv, sqlite3, json, re
from pathlib import Path

def guess_type(s: str) -> str:
    s = s.strip()
    if s == "": return "TEXT"
    if re.fullmatch(r"[+-]?\d+", s): return "INTEGER"
    if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?", s): return "REAL"
    return "TEXT"

def infer_types(rows, ncols):
    types = ["TEXT"] * ncols
    for r in rows[:1000]:
        for i, v in enumerate(r):
            t = guess_type(v)
            order = {"INTEGER":0,"REAL":1,"TEXT":2}
            if order[t] > order[types[i]]:
                types[i] = t
    return types

def load_csv(conn, path: Path, table: str, delimiter: str = ","):
    with path.open("r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f, delimiter=delimiter)
        header = next(rdr)
        rows = [row for row in rdr]
    types = infer_types(rows, len(header))
    cols = [f'"{h}" {t}' for h,t in zip(header, types)]
    conn.execute(f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(cols)});')
    q = f'INSERT INTO "{table}" ({", ".join([f'"{h}"' for h in header])}) VALUES ({", ".join(["?"]*len(header))});'
    with conn:
        conn.executemany(q, rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvs", nargs="+", help="CSV files to load (table name = filename without extension)")
    ap.add_argument("--sql", required=True, help="SQL query to run")
    ap.add_argument("-o","--out", help="Output CSV (default stdout)")
    ap.add_argument("--json", help="Output JSON file instead of CSV")
    ap.add_argument("--save", help="Persist DB to this sqlite path")
    ap.add_argument("--delimiter", default=",")
    args = ap.parse_args()

    conn = sqlite3.connect(args.save or ":memory:")
    for p in args.csvs:
        path = Path(p)
        table = path.stem
        load_csv(conn, path, table, delimiter=args.delimiter)

    cur = conn.execute(args.sql)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    if args.json:
        Path(args.json).write_text(json.dumps([dict(zip(cols, r)) for r in rows], ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {args.json} with {len(rows)} rows")
    else:
        import sys, csv as _csv
        w = _csv.writer(sys.stdout if not args.out else open(args.out, "w", encoding="utf-8", newline=""))
        w.writerow(cols)
        w.writerows(rows)
        if args.out: print(f"Wrote {args.out} with {len(rows)} rows")
    if args.save and args.save != ":memory:":
        conn.commit(); conn.close()

if __name__ == "__main__":
    main()
