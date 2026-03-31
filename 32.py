
"""
32.py — PII Anonymizer (emails, phones, IPs, credit cards, names via simple heuristics)
Features:
  - Reads text from file/stdin; writes anonymized text
  - Replaces with consistent tokens (EMAIL_1, PHONE_2, etc.)
  - Preserves string length with masking option (--mask) to keep formats
  - JSON report of counts by type with --report
Usage:
  python 32.py redact input.txt -o out.txt --mask --report report.json
"""
import argparse, json, re, sys
from pathlib import Path

RX = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"\b(?:\+?\d{1,3}[ -]?)?(?:\(?\d{3}\)?[ -]?)?\d{3}[ -]?\d{2,4}\b"),
    "ip": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
    "cc": re.compile(r"\b(?:\d[ -]?){13,19}\b"),
    "name": re.compile(r"\b([A-Z][a-z]+\s+[A-Z][a-z]+)\b"),
}

def mask_like(s: str, token: str) -> str:
    # Keep separators, replace alnum with X; prefix with token tag
    out = []
    it = iter(token)
    for ch in s:
        if ch.isalnum():
            out.append("X")
        else:
            out.append(ch)
    return "".join(out)

def anonymize(text: str, mask: bool):
    counters = {k:0 for k in RX.keys()}
    maps = {k:{} for k in RX.keys()}
    def repl(kind):
        def fn(m):
            s = m.group(0)
            if s in maps[kind]:
                tag = maps[kind][s]
            else:
                counters[kind] += 1
                tag = f"{kind.upper()}_{counters[kind]}"
                maps[kind][s] = tag
            return mask_like(s, tag) if mask else f"<{tag}>"
        return fn
    for kind, rx in RX.items():
        text = rx.sub(repl(kind), text)
    return text, {k: counters[k] for k in RX.keys()}

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("redact")
    p.add_argument("file")
    p.add_argument("-o","--out")
    p.add_argument("--mask", action="store_true")
    p.add_argument("--report")

    args = ap.parse_args()
    src = Path(args.file).read_text(encoding="utf-8") if args.file != "-" else sys.stdin.read()
    red, counts = anonymize(src, args.mask)
    if args.out:
        Path(args.out).write_text(red, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(red)
    if args.report:
        Path(args.report).write_text(json.dumps(counts, indent=2), encoding="utf-8")
        print(f"Wrote {args.report}")

if __name__ == "__main__":
    main()
