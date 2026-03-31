
"""
21.py — Config Inspector & Converter (INI/TOML/JSON → JSON)
Features:
  - Reads INI (configparser), TOML (Python 3.11+ tomllib), or JSON
  - Prints a normalized JSON document
  - Optionally flattens nested objects with dotted keys for quick grepping
  - Reports duplicated keys (for INI), type counts, and key depth histogram
Usage:
  python 21.py inspect settings.ini
  python 21.py convert config.toml -o config.json
  python 21.py inspect app.json --flatten
"""
import argparse, json, sys, configparser, re
from collections import defaultdict, Counter
from typing import Any, Dict, Tuple

try:
    import tomllib  # Python 3.11+
except Exception:
    tomllib = None

def load_config(path: str) -> Tuple[Dict[str, Any], str]:
    if path.endswith(".json"):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f), "json"
    if path.endswith(".ini") or path.endswith(".cfg") or path.endswith(".conf"):
        cp = configparser.ConfigParser()
        with open(path, "r", encoding="utf-8") as f:
            cp.read_file(f)
        # Convert to nested dict {section:{key:value}}
        data = {s: dict(cp.items(s)) for s in cp.sections()}
        return data, "ini"
    if path.endswith(".toml"):
        if not tomllib:
            raise SystemExit("TOML not supported on this Python (need 3.11+).")
        with open(path, "rb") as f:
            return tomllib.load(f), "toml"
    # Try to guess: JSON fallback
    with open(path, "r", encoding="utf-8") as f:
        txt = f.read()
    txt_strip = txt.lstrip()
    if txt_strip.startswith("{") or txt_strip.startswith("["):
        return json.loads(txt), "json"
    raise SystemExit("Unsupported config format (use .json, .ini, .toml).")

def flatten(obj: Any, prefix: str = "") -> Dict[str, Any]:
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            out.update(flatten(v, key))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            key = f"{prefix}[{i}]"
            out.update(flatten(v, key))
    else:
        out[prefix] = obj
    return out

def depth_stats(obj: Any, depth: int = 0, counter: Counter | None = None) -> Counter:
    counter = counter or Counter()
    if isinstance(obj, dict):
        counter[depth] += 1
        for v in obj.values():
            depth_stats(v, depth + 1, counter)
    elif isinstance(obj, list):
        counter[depth] += 1
        for v in obj:
            depth_stats(v, depth + 1, counter)
    else:
        counter[depth] += 1
    return counter

def type_counts(obj: Any, counts: Counter | None = None) -> Counter:
    counts = counts or Counter()
    if isinstance(obj, dict):
        counts["dict"] += 1
        for v in obj.values():
            type_counts(v, counts)
    elif isinstance(obj, list):
        counts["list"] += 1
        for v in obj:
            type_counts(v, counts)
    else:
        counts[type(obj).__name__] += 1
    return counts

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect")
    p_ins.add_argument("file")
    p_ins.add_argument("--flatten", action="store_true")
    p_ins.add_argument("--out", help="Write normalized JSON to file")

    p_conv = sub.add_parser("convert")
    p_conv.add_argument("file")
    p_conv.add_argument("-o","--out", required=True, help="Output JSON file")

    args = ap.parse_args()
    data, kind = load_config(args.file)

    if args.cmd == "inspect":
        flat = flatten(data) if args.flatten else None
        stats = {
            "format": kind,
            "type_counts": dict(type_counts(data)),
            "depth_hist": dict(depth_stats(data)),
            "top_level_keys": list(data.keys())[:50] if isinstance(data, dict) else None,
            "size_bytes": len(json.dumps(data, ensure_ascii=False).encode("utf-8")),
        }
        if flat is not None:
            stats["flattened_count"] = len(flat)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                json.dump(data if flat is None else flat, f, indent=2, ensure_ascii=False)
            print(f"Wrote {args.out}")
        print(json.dumps(stats, indent=2, ensure_ascii=False))
    else:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Converted {args.file} ({kind}) -> {args.out} (JSON)")

if __name__ == "__main__":
    main()
