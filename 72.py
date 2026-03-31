
"""
72.py — yaralite: Simple file scanner with JSON rules (regex/hex/ascii)
Rule JSON example (list of rules):
  [
    {"name":"CreditCard","type":"regex","pattern":"\b(?:\d[ -]*?){13,16}\b","ignore_case":true},
    {"name":"PNG","type":"hex","pattern":"89504e470d0a1a0a"},
    {"name":"APIKey","type":"ascii","pattern":"AKIA[0-9A-Z]{16}"}
  ]
Usage:
  python 72.py rules.json /path/to/scan --include "*.txt" --exclude ".git/*" --json report.json
"""
import argparse, fnmatch, json, os, re, binascii
from pathlib import Path

def iter_files(root: Path, includes, excludes):
    if root.is_file():
        yield root; return
    for p, dirs, files in os.walk(root):
        rel = Path(p).relative_to(root).as_posix()
        nd = []
        for d in dirs:
            dr = f"{rel}/{d}".strip("./")
            if any(fnmatch.fnmatch(dr, g) or fnmatch.fnmatch(d, g) for g in excludes):
                continue
            nd.append(d)
        dirs[:] = nd
        for name in files:
            pr = f"{rel}/{name}".strip("./")
            if includes and not any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in includes):
                continue
            if any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(pr, g) for g in excludes):
                continue
            yield Path(p)/name

def load_rules(path: Path):
    rules = json.loads(path.read_text(encoding="utf-8"))
    compiled = []
    for r in rules:
        typ = r.get("type","regex")
        name = r.get("name","rule")
        pat = r.get("pattern","")
        if typ == "regex":
            flags = re.S | (re.I if r.get("ignore_case") else 0)
            rx = re.compile(pat, flags)
            compiled.append(("regex", name, rx))
        elif typ == "hex":
            try:
                b = binascii.unhexlify(pat)
            except Exception:
                b = b""
            compiled.append(("bytes", name, b))
        elif typ == "ascii":
            compiled.append(("bytes", name, pat.encode("utf-8")))
    return compiled

def scan_file(path: Path, rules):
    res = []
    data = b""
    try:
        data = path.read_bytes()
    except Exception:
        return res
    text = None
    for typ, name, obj in rules:
        if typ == "regex":
            if text is None:
                try: text = data.decode("utf-8", errors="ignore")
                except Exception: text = ""
            for m in obj.finditer(text):
                s, e = m.start(), m.end()
                snippet = text[max(0, s-40):min(len(text), e+40)]
                res.append({"rule": name, "type":"regex", "span":[s,e], "snippet": snippet})
        else:
            # bytes search
            i = 0
            needle = obj
            while True:
                j = data.find(needle, i)
                if j == -1: break
                s = j; e = j + len(needle)
                snippet = data[max(0, s-40):min(len(data), e+40)].decode("utf-8", errors="ignore")
                res.append({"rule": name, "type":"bytes", "span":[s,e], "snippet": snippet})
                i = j + 1
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rules")
    ap.add_argument("path")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--json")
    args = ap.parse_args()
    rules = load_rules(Path(args.rules))
    hits = []
    for f in iter_files(Path(args.path), args.include, args.exclude):
        res = scan_file(f, rules)
        if res:
            print(f"{f}: {len(res)} hit(s)")
            hits.append({"file": str(f), "matches": res})
    if args.json:
        Path(args.json).write_text(json.dumps({"files": hits}, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {args.json}")

if __name__ == "__main__":
    main()
