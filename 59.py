
"""
59.py — INI Merge & Env Expansion
Features:
  - Load multiple .ini files (ConfigParser format) and merge (later files override)
  - Expand ${ENV_VAR:-default} in values
  - Detect conflicts (same key with different values across inputs) and report
  - Write merged output
Usage:
  python 59.py base.ini override.ini -o merged.ini --report report.txt
"""
import argparse, configparser, os, re
from pathlib import Path

ENV_RX = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*) (?::-(.*?) )?\}", re.X)

def env_expand(s: str) -> str:
    def repl(m):
        var = m.group(1); default = m.group(2) or ""
        return os.environ.get(var, default)
    prev = None; cur = s
    for _ in range(5):
        prev = cur
        cur = ENV_RX.sub(repl, cur)
        if cur == prev: break
    return cur

def load_ini(path: Path):
    cfg = configparser.ConfigParser()
    cfg.read(path, encoding="utf-8")
    return cfg

def merge(files):
    merged = configparser.ConfigParser()
    merged.optionxform = str  # preserve case
    conflicts = []
    seen = {}
    for f in files:
        cfg = load_ini(f)
        for sect in cfg.sections():
            if not merged.has_section(sect):
                merged.add_section(sect)
            for k, v in cfg.items(sect):
                vv = env_expand(v)
                key = (sect, k)
                if key in seen and seen[key] != vv:
                    conflicts.append((sect, k, seen[key], vv, f.name))
                seen[key] = vv
                merged.set(sect, k, vv)
    return merged, conflicts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inis", nargs="+")
    ap.add_argument("-o","--out", required=True)
    ap.add_argument("--report")
    args = ap.parse_args()
    files = [Path(p) for p in args.inis]
    merged, conflicts = merge(files)
    with open(args.out, "w", encoding="utf-8") as f:
        merged.write(f)
    print(f"Wrote {args.out}")
    if args.report:
        with open(args.report, "w", encoding="utf-8") as r:
            for sect, k, a, b, fname in conflicts:
                r.write(f"[{sect}] {k}: '{a}' -> '{b}' (from {fname})\n")
        print(f"Wrote {args.report} with {len(conflicts)} conflicts")

if __name__ == "__main__":
    main()
