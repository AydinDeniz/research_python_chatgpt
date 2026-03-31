
"""
53.py — csvdiff: Compare two CSVs by key columns and emit inserts/updates/deletes
Features:
  - Keys: one or more columns specified by name
  - Reports rows present only in NEW (inserts), only in OLD (deletes), and differing (updates)
  - Output: JSON report and/or CSVs for inserts/updates/deletes
  - Update detection compares non-key columns and lists changed fields per row
Usage:
  python 53.py old.csv new.csv --key id --json diff.json --out-dir out/
"""
import argparse, csv, json
from pathlib import Path
from typing import List, Tuple

def load_csv(path: Path):
    with path.open("r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f)
        header = next(rdr)
        rows = [row for row in rdr]
    return header, rows

def index_by_key(header: List[str], rows: List[List[str]], keys: List[str]):
    idx = [header.index(k) for k in keys]
    map_ = {}
    for r in rows:
        key = tuple(r[i] for i in idx)
        map_[key] = r
    return map_

def diff(old_h, old_r, new_h, new_r, keys: List[str]):
    assert old_h == new_h, "CSV headers must match for comparison"
    key_idx = [old_h.index(k) for k in keys]
    key_set = set(key_idx)
    old_map = index_by_key(old_h, old_r, keys)
    new_map = index_by_key(new_h, new_r, keys)
    inserts = []
    deletes = []
    updates = []  # (key tuple, changes dict)
    for k, new_row in new_map.items():
        if k not in old_map:
            inserts.append(new_row)
        else:
            old_row = old_map[k]
            changes = {}
            for i, (oh, nv, ov) in enumerate(zip(old_h, new_row, old_row)):
                if i in key_set: 
                    continue
                if (nv or "") != (ov or ""):
                    changes[oh] = {"old": ov, "new": nv}
            if changes:
                updates.append({"key": list(k), "changes": changes, "row": new_row})
    for k, old_row in old_map.items():
        if k not in new_map:
            deletes.append(old_row)
    return inserts, updates, deletes

def write_csv(path: Path, header: List[str], rows: List[List[str]]):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--key", action="append", required=True)
    ap.add_argument("--json", help="Write JSON diff report")
    ap.add_argument("--out-dir", help="Write inserts.csv, updates.csv, deletes.csv to this directory")
    args = ap.parse_args()

    old_h, old_r = load_csv(Path(args.old))
    new_h, new_r = load_csv(Path(args.new))
    ins, upd, del_ = diff(old_h, old_r, new_h, new_r, args.key)

    if args.out_dir:
        outd = Path(args.out_dir); outd.mkdir(parents=True, exist_ok=True)
        write_csv(outd/"inserts.csv", new_h, ins)
        # For updates, write the "new" rows; also emit a changes.json alongside
        write_csv(outd/"updates.csv", new_h, [u["row"] for u in upd])
        Path(outd/"updates.changes.json").write_text(json.dumps(upd, indent=2, ensure_ascii=False), encoding="utf-8")
        write_csv(outd/"deletes.csv", old_h, del_)

    report = {"keys": args.key, "inserts": len(ins), "updates": len(upd), "deletes": len(del_)}
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
