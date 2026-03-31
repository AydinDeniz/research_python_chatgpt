
"""
48.py — CSV Data Validator using Rule JSON
Features:
  - Validates a CSV against a rules file (JSON) describing per-column constraints:
    * required (bool), type (integer|real|string|date|email), regex, min, max, choices, unique
  - Reports row-level and summary stats; can write a "clean" CSV with only valid rows
  - Date parsing supports format strings (default: %Y-%m-%d)
Rules JSON example:
  {
    "delimiter": ",",
    "columns": {
      "id": {"required": true, "type": "integer", "unique": true},
      "email": {"type": "email", "required": true},
      "age": {"type": "integer", "min": 0, "max": 150}
    }
  }
Usage:
  python 48.py data.csv rules.json --report report.json --clean clean.csv
"""
import argparse, csv, json, re
from pathlib import Path
from datetime import datetime

EMAIL_RX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

def parse_value(s: str, t: str, fmt: str | None):
    if t == "integer":
        return int(s)
    if t == "real":
        return float(s)
    if t == "string" or t is None:
        return s
    if t == "date":
        return datetime.strptime(s, fmt or "%Y-%m-%d")
    if t == "email":
        if EMAIL_RX.match(s): return s
        raise ValueError("invalid email")
    return s

def validate_csv(csv_path: Path, rules_path: Path, report_path: Path | None, clean_path: Path | None):
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    delim = rules.get("delimiter", ",")
    columns = rules.get("columns", {})
    uniques = {col: set() for col, r in columns.items() if r.get("unique")}

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f, delimiter=delim)
        header = next(rdr)
        idx = {h:i for i,h in enumerate(header)}
        errors = []
        valid_rows = []
        total = 0
        for rownum, row in enumerate(rdr, start=2):
            total += 1
            row_ok = True
            row_errs = []
            for col, rule in columns.items():
                if col not in idx:
                    row_ok = False; row_errs.append(f"{col}: missing column in header"); continue
                i = idx[col]
                val = row[i].strip()
                if rule.get("required") and val == "":
                    row_ok = False; row_errs.append(f"{col}: required"); continue
                if val == "":
                    continue
                t = rule.get("type")
                try:
                    parsed = parse_value(val, t, rule.get("format"))
                except Exception as e:
                    row_ok = False; row_errs.append(f"{col}: type {t} error: {e}"); continue
                if "regex" in rule and not re.search(rule["regex"], val):
                    row_ok = False; row_errs.append(f"{col}: regex mismatch")
                if "min" in rule or "max" in rule:
                    try:
                        num = float(val) if t in ("integer","real") else len(val)
                        if "min" in rule and num < rule["min"]:
                            row_ok = False; row_errs.append(f"{col}: below min")
                        if "max" in rule and num > rule["max"]:
                            row_ok = False; row_errs.append(f"{col}: above max")
                    except Exception:
                        pass
                if "choices" in rule and val not in rule["choices"]:
                    row_ok = False; row_errs.append(f"{col}: not in choices")
                if col in uniques:
                    key = val
                    if key in uniques[col]:
                        row_ok = False; row_errs.append(f"{col}: duplicate (unique)")
                    else:
                        uniques[col].add(key)
            if row_ok:
                valid_rows.append(row)
            else:
                errors.append({"row": rownum, "errors": row_errs})
    report = {"total_rows": total, "valid_rows": len(valid_rows), "invalid_rows": len(errors), "errors": errors}
    if report_path:
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if clean_path:
        with clean_path.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=delim)
            w.writerow(header); w.writerows(valid_rows)
    return report

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("rules")
    ap.add_argument("--report")
    ap.add_argument("--clean")
    args = ap.parse_args()
    rep = validate_csv(Path(args.csv), Path(args.rules), Path(args.report) if args.report else None, Path(args.clean) if args.clean else None)
    print(json.dumps({"total": rep["total_rows"], "valid": rep["valid_rows"], "invalid": rep["invalid_rows"]}, indent=2))

if __name__ == "__main__":
    main()
