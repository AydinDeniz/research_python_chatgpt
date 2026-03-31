
"""
100.py — logscrub: PII anonymizer/redactor for logs (configurable)
Features:
  - Patterns for emails, IPv4/IPv6, URLs, credit-like numbers, phone numbers; configurable via JSON
  - Actions: redact (****), hash (stable SHA256 short), keep-last-N digits (mask prefix), replace with tokens
  - Streams stdin→stdout or file→file; --dry-run shows a before/after diff-like preview
  - Built-in rules can be toggled with --no-defaults
Usage:
  echo "user john@example.com from 10.2.3.4" | python 100.py --hash --keep-last 4
  python 100.py --in app.log --out app.redacted.log --config rules.json
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

DEFAULTS = {
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "ipv4": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "ipv6": r"\b(?:[A-Fa-f0-9]{1,4}:){2,7}[A-Fa-f0-9]{1,4}\b",
    "url": r"\bhttps?://[\w.-]+(?:/[\w./?%&=+-]*)?\b",
    "cc": r"\b(?:\d[ -]*?){13,19}\b",
    "phone": r"\+?\d[\d -]{7,}\d",
}

def short_hash(s, n=10):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:n]

def build_patterns(config_path, use_defaults=True):
    pats = {}
    if use_defaults:
        pats.update(DEFAULTS)
    if config_path:
        cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
        # cfg: {"name":"regex", ...}
        pats.update(cfg)
    compiled = {name: re.compile(rx) for name, rx in pats.items()}
    return compiled

def transform(match, mode, keep_last, token_prefix):
    text = match.group(0)
    if mode == "redact":
        if keep_last:
            return "*" * max(0, len(text)-keep_last) + text[-keep_last:]
        return "****"
    if mode == "hash":
        return token_prefix + short_hash(text)
    return text  # none

def scrub_line(line, patterns, mode, keep_last, token_prefix):
    # apply all patterns without overlapping confusion: sequential replace
    for name, rx in patterns.items():
        line = rx.sub(lambda m: transform(m, mode, keep_last, f"{token_prefix}{name}_"), line)
    return line

def preview_diff(orig, after, width=80):
    # Simple inline preview: show changed lines with markers
    o = orig.splitlines(); a = after.splitlines()
    out = []
    n = max(len(o), len(a))
    for i in range(n):
        lo = o[i] if i < len(o) else ""
        la = a[i] if i < len(a) else ""
        mark = " " if lo == la else "*"
        if mark == "*":
            out.append(f"- {lo[:width]}")
            out.append(f"+ {la[:width]}")
    return "\n".join(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="infile")
    ap.add_argument("--out", dest="outfile")
    ap.add_argument("--config")
    ap.add_argument("--no-defaults", action="store_true")
    ap.add_argument("--mode", choices=["none","redact","hash"], default="redact")
    ap.add_argument("--keep-last", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    patterns = build_patterns(args.config, use_defaults=(not args.no_defaults))

    if args.infile:
        text = Path(args.infile).read_text(encoding="utf-8")
    else:
        text = sys.stdin.read()
    after = "\n".join(scrub_line(ln, patterns, args.mode, args.keep_last, "") for ln in text.splitlines())
    if args.dry_run:
        print(preview_diff(text, after))
        return
    if args.outfile:
        Path(args.outfile).write_text(after, encoding="utf-8")
    else:
        sys.stdout.write(after)

if __name__ == "__main__":
    main()
