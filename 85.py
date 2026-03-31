
"""
85.py — csvdelta: Diff two CSVs by key(s) and emit/apply a patch
Features:
  - Modes:
      diff: produce JSON patch with added/removed/updated rows
      apply: apply a patch to an original CSV to reproduce the new CSV
  - Keys: one or more columns specified by --key; stable order by key
Usage:
  # create patch
  python 85.py diff old.csv new.csv --key id --out patch.json
  # apply patch
  python 85.py apply old.csv --patch patch.json --out new.csv
"""
import argparse, csv, json
from pathlib import Path

def load_csv(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        rdr = csv.DictReader(f)
        return rdr.fieldnames, list(rdr)

def to_key(row, keys):
    return tuple(row.get(k, "") for k in keys)

def make_patch(old_rows, new_rows, keys):
    old_map = {to_key(r, keys): r for r in old_rows}
    new_map = {to_key(r, keys): r for r in new_rows}
    added = []; removed = []; updated = []
    for k in new_map.keys() - old_map.keys():
        added.append(new_map[k])
    for k in old_map.keys() - new_map.keys():
        removed.append(old_map[k])
    for k in new_map.keys() & old_map.keys():
        a = old_map[k]; b = new_map[k]
        if a != b:
            diffs = {col: {"from": a.get(col, ""), "to": b.get(col, "")} for col in set(a.keys()) | set(b.keys()) if a.get(col, "") != b.get(col, "")}
            updated.append({"key": list(k), "changes": diffs})
    return {"added": added, "removed": removed, "updated": updated, "keys": keys}

def apply_patch(old_header, old_rows, patch, out_path):
    keys = patch["keys"]
    # build map
    rows = {to_key(r, keys): r for r in old_rows}
    for r in patch.get("removed", []):
        rows.pop(to_key(r, keys), None)
    for r in patch.get("added", []):
        rows[to_key(r, keys)] = r
    for up in patch.get("updated", []):
        k = tuple(up["key"])
        base = rows.get(k, {})
        for col, ch in up["changes"].items():
            base[col] = ch["to"]
        rows[k] = base
    # header union
    all_cols = list(dict.fromkeys(old_header + [c for r in rows.values() for c in r.keys()]))
    # write in key order
    ordered = sorted(rows.values(), key=lambda r: to_key(r, keys))
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=all_cols)
        w.writeheader()
        for r in ordered:
            w.writerow(r)
    return out_path

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_d = sub.add_parser("diff"); p_d.add_argument("old"); p_d.add_argument("new"); p_d.add_argument("--key", action="append", required=True); p_d.add_argument("--out", required=True)
    p_a = sub.add_parser("apply"); p_a.add_argument("old"); p_a.add_argument("--patch", required=True); p_a.add_argument("--out", required=True)
    args = ap.parse_args()

    if args.cmd == "diff":
        old_h, old_r = load_csv(args.old)
        new_h, new_r = load_csv(args.new)
        patch = make_patch(old_r, new_r, args.key)
        Path(args.out).write_text(json.dumps(patch, indent=2), encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        old_h, old_r = load_csv(args.old)
        patch = json.loads(Path(args.patch).read_text(encoding="utf-8"))
        apply_patch(old_h, old_r, patch, args.out)
        print(f"Wrote {args.out}")

if __name__ == "__main__":
    main()
