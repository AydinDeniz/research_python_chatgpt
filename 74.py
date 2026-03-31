
"""
74.py — pretty: Pretty-print / minify JSON, XML, or CSV→Markdown
Features:
  - JSON: pretty (default) or --minify; validate structure
  - XML: pretty-print with indentation
  - CSV: convert to Markdown table (first row is header)
Usage:
  python 74.py input.json --out out.json
  python 74.py input.xml --out out.xml
  python 74.py input.csv --md out.md
  echo '{"a":1}' | python 74.py - --out -
"""
import argparse, csv, json, sys, xml.dom.minidom
from pathlib import Path

def fmt_json(inp: str, out: str, minify: bool):
    data = json.loads(inp)
    return json.dumps(data, separators=(",",":") if minify else None, indent=None if minify else 2, ensure_ascii=False)

def fmt_xml(inp: str):
    dom = xml.dom.minidom.parseString(inp.encode("utf-8"))
    return dom.toprettyxml(indent="  ")

def csv_to_md(text: str):
    import io
    rdr = csv.reader(io.StringIO(text))
    rows = list(rdr)
    if not rows: return ""
    header = rows[0]
    body = rows[1:]
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"]*len(header)) + " |"]
    for r in body:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="Path or '-' for stdin")
    ap.add_argument("--out", default="-")
    ap.add_argument("--minify", action="store_true", help="For JSON only")
    ap.add_argument("--md", action="store_true", help="CSV→Markdown (overrides --out extension)")
    args = ap.parse_args()

    data = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8", errors="ignore")
    ext = (Path(args.input).suffix.lower() if args.input != "-" else "")
    result = ""
    if args.md or ext == ".csv":
        result = csv_to_md(data)
    elif ext == ".xml":
        result = fmt_xml(data)
    else:  # JSON by default
        result = fmt_json(data, args.out, args.minify)
    if args.out == "-":
        sys.stdout.write(result)
    else:
        Path(args.out).write_text(result, encoding="utf-8")
        print(f"Wrote {args.out}")

if __name__ == "__main__":
    main()
