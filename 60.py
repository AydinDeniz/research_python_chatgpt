
"""
60.py — .env Auditor & Merger
Features:
  - Parse .env files (KEY=VALUE, supports quoted values, comments)
  - Validate keys (A-Z0-9_); detect duplicates, empty values, and suspicious placeholders like "changeme"
  - Merge multiple .envs; later files override; output sorted by key
  - Report summary JSON
Usage:
  python 60.py base.env prod.env --out merged.env --report report.json
"""
import argparse, json, re
from pathlib import Path

LINE_RX = re.compile(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$')
QUOTED_RX = re.compile(r'^(?:"([^"]*)"|\'([^\']*)\'|([^#]*))')
SUSPECT = re.compile(r"(?i)changeme|default|password|secret|todo")

def parse_env(path: Path):
    data = {}
    dups = []
    empties = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.rstrip("\n")
            if not line or line.strip().startswith("#"):
                continue
            m = LINE_RX.match(line)
            if not m:
                continue
            key, rest = m.group(1), m.group(2).strip()
            m2 = QUOTED_RX.match(rest)
            val = (m2.group(1) or m2.group(2) or m2.group(3) or "").strip()
            # strip trailing comments for unquoted
            if not (rest.startswith('"') or rest.startswith("\'")) and "#" in val:
                val = val.split("#",1)[0].rstrip()
            if key in data:
                dups.append((key, i))
            data[key] = val
            if val == "":
                empties.append(key)
    return data, dups, empties

def merge_envs(paths):
    merged = {}
    dup_keys = []
    empties = set()
    per_file = {}
    for p in paths:
        data, dups, em = parse_env(p)
        per_file[p.name] = list(data.keys())
        dup_keys.extend([(p.name, k, ln) for k, ln in dups])
        for k, v in data.items():
            merged[k] = v
        empties.update(em)
    return merged, dup_keys, sorted(list(empties)), per_file

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--report")
    args = ap.parse_args()
    paths = [Path(p) for p in args.files]
    merged, dup_keys, empties, per_file = merge_envs(paths)
    # suspicious
    suspicious = [k for k, v in merged.items() if SUSPECT.search(v)]
    # write
    with open(args.out, "w", encoding="utf-8") as f:
        for k in sorted(merged.keys()):
            v = merged[k]
            if any(ch in v for ch in "\n\r"):
                v = v.replace("\n","\\n").replace("\r","\\r")
            f.write(f"{k}={v}\n")
    print(f"Wrote {args.out} with {len(merged)} keys.")
    if args.report:
        rep = {
            "files": [p.name for p in paths],
            "total_keys": len(merged),
            "duplicates_in_files": dup_keys,
            "empty_values": empties,
            "suspicious_values": suspicious,
            "keys_per_file": per_file
        }
        Path(args.report).write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {args.report}")

if __name__ == "__main__":
    main()
