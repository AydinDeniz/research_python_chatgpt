
"""
76.py — sqlite-csv: Import CSV to SQLite and export query results
Features:
  - Import: create table with inferred column types (INTEGER/REAL/TEXT)
  - Export: run a SQL query and save results to CSV (or stdout with --out -)
  - Options: --table, --delimiter, --if-exists (replace/append/fail)
Usage:
  # import
  python 76.py import db.sqlite data.csv --table users --delimiter "," --if-exists replace
  # export
  python 76.py export db.sqlite "SELECT * FROM users WHERE age>=18" --out adults.csv
"""
import argparse, csv, sqlite3, sys
from pathlib import Path

def infer_type(values, sample=1000):
    n_int = n_float = 0
    for i, v in enumerate(values):
        if i >= sample: break
        s = (v or "").strip()
        if s == "":
            continue
        try:
            int(s); n_int += 1; continue
        except Exception:
            pass
        try:
            float(s); n_float += 1; continue
        except Exception:
            pass
    if n_int and not n_float:
        return "INTEGER"
    if n_float:
        return "REAL"
    return "TEXT"

def import_csv(db_path: Path, csv_path: Path, table: str, delimiter: str, if_exists: str):
    conn = sqlite3.connect(str(db_path))
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f, delimiter=delimiter)
        header = next(rdr)
        sample_rows = [row for _, row in zip(range(1000), rdr)]
    col_types = []
    cols_by_index = list(range(len(header)))
    cols_values = [[] for _ in cols_by_index]
    for r in sample_rows:
        for i in cols_by_index:
            cols_values[i].append(r[i] if i < len(r) else "")
    for i, name in enumerate(header):
        t = infer_type(cols_values[i]) if i < len(cols_values) else "TEXT"
        col_types.append((name, t))
    cur = conn.cursor()
    if if_exists == "replace":
        cur.execute(f"DROP TABLE IF EXISTS {table}")
    if if_exists == "fail":
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
        if cur.fetchone():
            raise SystemExit(f"Table {table} already exists (use --if-exists replace/append)")
    cols_sql = ", ".join([f'"{n}" {t}' for n,t in col_types])
    cur.execute(f'CREATE TABLE IF NOT EXISTS "{table}" ({cols_sql})')
    placeholders = ", ".join(["?"]*len(header))
    insert_sql = f'INSERT INTO "{table}" VALUES ({placeholders})'
    with open(csv_path, "r", encoding="utf-8", newline="") as f2:
        rdr2 = csv.reader(f2, delimiter=delimiter)
        next(rdr2)
        batch = []
        for row in rdr2:
            if len(row) < len(header): row += [""]*(len(header)-len(row))
            if len(row) > len(header): row = row[:len(header)]
            batch.append(row)
            if len(batch) >= 1000:
                cur.executemany(insert_sql, batch); conn.commit(); batch = []
        if batch:
            cur.executemany(insert_sql, batch); conn.commit()
    conn.close()
    print(f'Imported {csv_path} into {db_path}:{table}')

def export_query(db_path: Path, query: str, out: str, delimiter: str):
    conn = sqlite3.connect(str(db_path)); cur = conn.cursor()
    cur.execute(query)
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = cur.fetchall()
    if out == "-":
        w = csv.writer(sys.stdout, delimiter=delimiter)
        if cols: w.writerow(cols)
        for r in rows: w.writerow(r)
    else:
        with open(out, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=delimiter)
            if cols: w.writerow(cols)
            w.writerows(rows)
        print(f"Wrote {out} ({len(rows)} rows)")
    conn.close()

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_i = sub.add_parser("import")
    p_i.add_argument("db"); p_i.add_argument("csv")
    p_i.add_argument("--table", required=True)
    p_i.add_argument("--delimiter", default=",")
    p_i.add_argument("--if-exists", choices=["replace","append","fail"], default="replace")
    p_e = sub.add_parser("export")
    p_e.add_argument("db"); p_e.add_argument("query"); p_e.add_argument("--out", default="-"); p_e.add_argument("--delimiter", default=",")
    args = ap.parse_args()
    if args.cmd == "import":
        import_csv(Path(args.db), Path(args.csv), args.table, args.delimiter, args.if_exists)
    else:
        export_query(Path(args.db), args.query, args.out, args.delimiter)

if __name__ == "__main__":
    main()
