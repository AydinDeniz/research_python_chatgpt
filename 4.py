
"""
4.py — JSON to CSV converter with field-union schema and dotted flattening.
Usage:
  python 4.py input.json -o output.csv
  cat input.json | python 4.py -o output.csv
Notes:
  * Expects a JSON array of objects (or NDJSON via --ndjson).
  * Nested dicts are flattened with dot-separated keys.
  * Missing fields are left blank.
"""
import sys, json, argparse, csv
from typing import Any, Dict, List

def flatten(obj: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    out = {}
    for k, v in obj.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten(v, key))
        elif isinstance(v, list):
            # Join simple lists; JSON-encode complex
            if all(isinstance(i, (str, int, float, bool, type(None))) for i in v):
                out[key] = ",".join("" if i is None else str(i) for i in v)
            else:
                out[key] = json.dumps(v, ensure_ascii=False)
        else:
            out[key] = v
    return out

def read_json_stream(stdin_text: str, ndjson: bool) -> List[Dict[str, Any]]:
    if ndjson:
        rows = []
        for line in stdin_text.splitlines():
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
        return rows
    else:
        data = json.loads(stdin_text)
        if isinstance(data, dict):
            # allow an object with "data": [...]
            if "data" in data and isinstance(data["data"], list):
                return data["data"]
            raise SystemExit("Expected a JSON array or NDJSON")
        if not isinstance(data, list):
            raise SystemExit("Expected a JSON array")
        return data

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", help="Input JSON file (array or NDJSON w/ --ndjson). Reads stdin if omitted.")
    ap.add_argument("-o","--output", required=True, help="Output CSV file")
    ap.add_argument("--ndjson", action="store_true", help="Treat input as newline-delimited JSON")
    args = ap.parse_args()

    text = ""
    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            text = f.read()
    else:
        if sys.stdin.isatty():
            print("Reading from stdin... (Ctrl-D to finish)")
        text = sys.stdin.read()

    rows = read_json_stream(text, args.ndjson)
    flat_rows = [flatten(r) for r in rows]

    # Determine union of all keys, stable order by first appearance
    seen = {}
    for r in flat_rows:
        for k in r.keys():
            if k not in seen:
                seen[k] = None
    fieldnames = list(seen.keys())

    with open(args.output, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in flat_rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})

    print(f"Wrote {len(flat_rows)} rows to {args.output} with {len(fieldnames)} columns.")

if __name__ == "__main__":
    main()
