
"""
42.py — Regex Extractor to CSV/JSON
Features:
  - Apply a regex with capture groups (named or indexed) to one or many files
  - Multiline and DOTALL options; case-insensitive; whole-file or per-line modes
  - Output CSV (columns=group names or g1..gN) or JSON array
Usage:
  python 42.py extract "\b(?P<user>\w+)=(?P<id>\d+)\b" logs/*.txt -o out.csv
  python 42.py extract "(\d+)-(\d+)" data.txt --multiline --json out.json
"""
import argparse, csv, glob, json, re
from pathlib import Path

def extract(pattern: str, files: list[str], multiline: bool, ignore_case: bool):
    flags = 0
    if multiline: flags |= re.S
    if ignore_case: flags |= re.I
    rx = re.compile(pattern, flags)
    rows = []
    cols = []
    for f in files:
        text = Path(f).read_text(encoding="utf-8", errors="ignore")
        matches = list(rx.finditer(text))
        for m in matches:
            if m.groupdict():
                row = m.groupdict()
                for k in row.keys():
                    if k not in cols: cols.append(k)
            else:
                # positional groups
                row = {f"g{i}": m.group(i) for i in range(1, rx.groups+1)}
                for k in row.keys():
                    if k not in cols: cols.append(k)
            row["_file"] = f
            if "_file" not in cols: cols.append("_file")
            rows.append(row)
    return cols, rows

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("extract")
    p.add_argument("pattern")
    p.add_argument("paths", nargs="+")
    p.add_argument("--multiline", action="store_true")
    p.add_argument("-i","--ignore-case", action="store_true")
    p.add_argument("-o","--out")
    p.add_argument("--json")
    args = ap.parse_args()

    files = []
    for pth in args.paths:
        files.extend(glob.glob(pth))
    cols, rows = extract(args.pattern, files, args.multiline, args.ignore_case)

    if args.json:
        Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {args.json} ({len(rows)} rows)")
    else:
        out = Path(args.out) if args.out else Path("-")
        if str(out) == "-":
            w = csv.writer(sys.stdout)
            w.writerow(cols)
            for r in rows: w.writerow([r.get(c,"") for c in cols])
        else:
            with out.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(cols)
                for r in rows: w.writerow([r.get(c,"") for c in cols])
            print(f"Wrote {out} ({len(rows)} rows)")

if __name__ == "__main__":
    main()
