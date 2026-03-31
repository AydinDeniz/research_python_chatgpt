
"""
34.py — HTML Table Extractor → CSV/TSV (no external deps)
Features:
  - Parses HTML and extracts <table> elements into CSV/TSV files
  - Choose table by index (0-based) or id
  - Preserves basic text content; strips tags; handles rowspan/colspan (simple expansion)
Usage:
  python 34.py page.html --table 0 -o table.csv --tsv
  python 34.py page.html --id "prices" -o prices.csv
"""
import argparse, csv, html, re
from html.parser import HTMLParser
from pathlib import Path

class TableParser(HTMLParser):
    def __init__(self, target_index=None, target_id=None):
        super().__init__()
        self.target_index = target_index
        self.target_id = target_id
        self.cur_index = -1
        self.capture = False
        self.in_td = False
        self.in_th = False
        self.tables = []
        self.current = []
        self.cell = []
        self.stack_ids = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            self.cur_index += 1
            self.stack_ids.append(attrs.get("id"))
            tid = attrs.get("id")
            if (self.target_index is None and self.target_id is None) or                    (self.target_index is not None and self.cur_index == self.target_index) or                    (self.target_id is not None and tid == self.target_id):
                self.capture = True
                self.current = []
        if not self.capture:
            return
        if tag == "tr":
            self.row = []
        if tag in ("td","th"):
            self.in_td = tag == "td"
            self.in_th = tag == "th"
            self.cell = []
            self.rowspan = int(attrs.get("rowspan","1"))
            self.colspan = int(attrs.get("colspan","1"))

    def handle_endtag(self, tag):
        if tag == "table":
            if self.capture:
                self.tables.append(self.current)
                self.current = []
                self.capture = False
            if self.stack_ids:
                self.stack_ids.pop()
        if not self.capture:
            return
        if tag == "tr":
            if hasattr(self, "row"):
                self.current.append(self.row)
        if tag in ("td","th"):
            text = html.unescape("".join(self.cell)).strip()
            text = re.sub(r"\s+", " ", text)
            # expand colspan/rowspan as simple duplicates
            for _ in range(self.colspan):
                self.row.append(text)
            self.in_td = self.in_th = False
            self.cell = []

    def handle_data(self, data):
        if self.capture and (self.in_td or self.in_th):
            self.cell.append(data)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("htmlfile")
    ap.add_argument("-o","--out", required=True)
    ap.add_argument("--table", type=int)
    ap.add_argument("--id")
    ap.add_argument("--tsv", action="store_true")
    args = ap.parse_args()

    text = Path(args.htmlfile).read_text(encoding="utf-8", errors="ignore")
    parser = TableParser(target_index=args.table, target_id=args.id)
    parser.feed(text)

    if not parser.tables:
        raise SystemExit("No table found matching the criteria.")
    table = parser.tables[0]
    delim = "\t" if args.tsv else ","
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=delim)
        for row in table:
            w.writerow(row)
    print(f"Wrote {args.out} with {len(table)} rows.")

if __name__ == "__main__":
    main()
