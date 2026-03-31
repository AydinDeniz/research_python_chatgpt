
"""
98.py — etl_sqlite: Declarative ETL for CSV↔SQLite with indexing and exports
Pipeline JSON format example:
{
  "db": "data.sqlite",
  "steps": [
    {"load_csv": {"csv": "users.csv", "table": "users", "delimiter": ",", "if_exists": "replace"}},
    {"sql": "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)"},
    {"query_export": {"sql": "SELECT country, COUNT(*) AS n FROM users GROUP BY country", "csv": "country_counts.csv"}}
  ]
}
Features:
  - load_csv (inferred types int/real/text), sql (executes arbitrary SQL), query_export, vacuum
  - Safe-ish defaults: parameterless SQL allowed; for multi-statement use "sql_script": "...; ...;"
Usage:
  python 98.py pipeline.json
"""
import argparse, csv, json, sqlite3
from pathlib import Path

def infer_type(values, sample=1000):
    n_int = n_float = 0
    for i, s in enumerate(values):
        if i >= sample: break
        s = (s or "").strip()
        if s == "": continue
        try: int(s); n_int += 1; continue
        except Exception: pass
        try: float(s); n_float += 1; continue
        except Exception: pass
    if n_int and not n_float: return "INTEGER"
    if n_float: return "REAL"
    return "TEXT"

def load_csv(conn, csv_path, table, delimiter=",", if_exists="replace"):
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f, delimiter=delimiter)
        header = next(rdr)
        sample = [row for _, row in zip(range(1000), rdr)]
    col_types = []
    vals = [[] for _ in header]
    for r in sample:
        for i in range(len(header)):
            vals[i].append(r[i] if i < len(r) else "")
    for i, name in enumerate(header):
        col_types.append((name, infer_type(vals[i])))
    cur = conn.cursor()
    if if_exists == "replace":
        cur.execute(f"DROP TABLE IF EXISTS {table}")
    cur.execute(f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join([f"\"{n}\" {t}" for n,t in col_types])})')
    # insert all rows
    with open(csv_path, "r", encoding="utf-8", newline="") as f2:
        rdr2 = csv.reader(f2, delimiter=delimiter)
        next(rdr2)
        ph = ", ".join(["?"]*len(header))
        sql = f'INSERT INTO "{table}" VALUES ({ph})'
        batch = []
        for row in rdr2:
            if len(row) < len(header): row += [""]*(len(header)-len(row))
            if len(row) > len(header): row = row[:len(header)]
            batch.append(row)
            if len(batch) >= 1000:
                cur.executemany(sql, batch); conn.commit(); batch = []
        if batch: cur.executemany(sql, batch); conn.commit()

def query_export(conn, sql, out_csv, delimiter=","):
    cur = conn.cursor()
    cur.execute(sql)
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = cur.fetchall()
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=delimiter)
        if cols: w.writerow(cols)
        w.writerows(rows)

def run_pipeline(pipeline):
    db = pipeline.get("db", "etl.sqlite")
    conn = sqlite3.connect(db)
    for step in pipeline.get("steps", []):
        if "load_csv" in step:
            cfg = step["load_csv"]
            load_csv(conn, cfg["csv"], cfg["table"], cfg.get("delimiter", ","), cfg.get("if_exists","replace"))
            print(f'Loaded {cfg["csv"]} → {db}:{cfg["table"]}')
        elif "sql" in step:
            conn.execute(step["sql"]); conn.commit(); print("Executed SQL")
        elif "sql_script" in step:
            conn.executescript(step["sql_script"]); conn.commit(); print("Executed SQL script")
        elif "query_export" in step:
            cfg = step["query_export"]
            query_export(conn, cfg["sql"], cfg["csv"], cfg.get("delimiter", ",")); print(f'Exported query → {cfg["csv"]}')
        elif "vacuum" in step:
            conn.execute("VACUUM"); print("VACUUM done")
        else:
            raise SystemExit(f"Unknown step: {step}")
    conn.close()
    print("Pipeline complete.")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pipeline_json")
    args = ap.parse_args()
    pipe = json.loads(Path(args.pipeline_json).read_text(encoding="utf-8"))
    run_pipeline(pipe)

if __name__ == "__main__":
    main()
