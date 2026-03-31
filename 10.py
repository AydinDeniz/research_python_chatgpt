
"""
10.py — SQLite schema diff & migration suggester.
Compares two SQLite databases and prints human-readable diff with suggested SQL.
Usage:
  python 10.py old.db new.db --sql out.sql
Notes:
  - Detects added/removed tables, columns (name/type/null/default), indexes, and triggers.
  - Suggests ALTER TABLE ADD COLUMN for new columns; CREATE/DROP for tables and indexes.
  - Renames are not auto-detected (treated as drop+create).
"""
import argparse, sqlite3
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional

@dataclass
class Column:
    cid: int
    name: str
    type: str
    notnull: int
    dflt_value: Optional[str]
    pk: int

def get_tables(conn) -> List[str]:
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
    return [r[0] for r in cur.fetchall()]

def get_columns(conn, table: str) -> Dict[str, Column]:
    cur = conn.execute(f"PRAGMA table_info('{table}')")
    cols = {}
    for cid, name, ctype, notnull, dflt, pk in cur.fetchall():
        cols[name] = Column(cid, name, ctype or "", notnull, dflt, pk)
    return cols

def get_indexes(conn, table: str) -> Dict[str, str]:
    cur = conn.execute(f"PRAGMA index_list('{table}')")
    idxs = {}
    for _, name, unique, origin, partial in cur.fetchall():
        # index sql
        c2 = conn.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name=?", (name,)).fetchone()
        idxs[name] = c2[0] or ""
    return idxs

def get_triggers(conn, table: str) -> Dict[str, str]:
    cur = conn.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger' AND tbl_name=? ORDER BY name", (table,))
    return {name: sql or "" for name, sql in cur.fetchall()}

def diff_schemas(conn_old, conn_new):
    diff = {"tables_added": [], "tables_removed": [], "columns_added": {}, "columns_removed": {}, "indexes_added": {}, "indexes_removed": {}, "triggers_added": {}, "triggers_removed": {}}
    old_tables = set(get_tables(conn_old))
    new_tables = set(get_tables(conn_new))

    for t in sorted(new_tables - old_tables):
        diff["tables_added"].append(t)
    for t in sorted(old_tables - new_tables):
        diff["tables_removed"].append(t)

    for t in sorted(new_tables & old_tables):
        old_cols = get_columns(conn_old, t)
        new_cols = get_columns(conn_new, t)
        add_cols = [c for c in new_cols.keys() - old_cols.keys()]
        rem_cols = [c for c in old_cols.keys() - new_cols.keys()]
        if add_cols:
            diff["columns_added"][t] = [new_cols[c].__dict__ for c in add_cols]
        if rem_cols:
            diff["columns_removed"][t] = [old_cols[c].__dict__ for c in rem_cols]

        old_idx = get_indexes(conn_old, t)
        new_idx = get_indexes(conn_new, t)
        add_idx = [name for name in new_idx.keys() - old_idx.keys()]
        rem_idx = [name for name in old_idx.keys() - new_idx.keys()]
        if add_idx:
            diff["indexes_added"][t] = {name: new_idx[name] for name in add_idx}
        if rem_idx:
            diff["indexes_removed"][t] = {name: old_idx[name] for name in rem_idx}

        old_tr = get_triggers(conn_old, t)
        new_tr = get_triggers(conn_new, t)
        add_tr = [name for name in new_tr.keys() - old_tr.keys()]
        rem_tr = [name for name in old_tr.keys() - new_tr.keys()]
        if add_tr:
            diff["triggers_added"][t] = {name: new_tr[name] for name in add_tr}
        if rem_tr:
            diff["triggers_removed"][t] = {name: old_tr[name] for name in rem_tr}
    return diff

def suggest_sql(diff) -> List[str]:
    stmts: List[str] = []
    for t in diff["tables_added"]:
        stmts.append(f"-- Table added: {t} (manual: CREATE TABLE ...)")
    for t in diff["tables_removed"]:
        stmts.append(f"DROP TABLE IF EXISTS "{t}";")
    for t, cols in diff["columns_added"].items():
        for c in cols:
            null_sql = " NOT NULL" if c["notnull"] else ""
            dflt_sql = f" DEFAULT {c['dflt_value']}" if c["dflt_value"] is not None else ""
            stmts.append(f'ALTER TABLE "{t}" ADD COLUMN "{c["name"]}" {c["type"]}{null_sql}{dflt_sql};')
    for t, idxs in diff["indexes_removed"].items():
        for name in idxs.keys():
            stmts.append(f'DROP INDEX IF EXISTS "{name}";')
    for t, idxs in diff["indexes_added"].items():
        for name, sql in idxs.items():
            if sql:
                stmts.append(sql + ";")
            else:
                stmts.append(f"-- Index added (unknown SQL): {name} on {t}")
    for t, trs in diff["triggers_removed"].items():
        for name in trs.keys():
            stmts.append(f'DROP TRIGGER IF EXISTS "{name}";')
    for t, trs in diff["triggers_added"].items():
        for name, sql in trs.items():
            if sql:
                stmts.append(sql + ";")
            else:
                stmts.append(f"-- Trigger added (unknown SQL): {name} on {t}")
    return stmts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old_db")
    ap.add_argument("new_db")
    ap.add_argument("--sql", help="Write suggested SQL to file")
    args = ap.parse_args()

    conn_old = sqlite3.connect(args.old_db)
    conn_new = sqlite3.connect(args.new_db)

    diff = diff_schemas(conn_old, conn_new)

    import json
    print(json.dumps(diff, indent=2))

    if args.sql:
        stmts = suggest_sql(diff)
        with open(args.sql, "w", encoding="utf-8") as f:
            f.write("\n".join(stmts) + "\n")
        print(f"Suggested SQL written to {args.sql}")

if __name__ == "__main__":
    main()
