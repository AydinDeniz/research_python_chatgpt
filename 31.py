
"""
31.py — Config Overlay & Env Expansion (JSON/TOML) with "get" queries
Features:
  - Load base + one or more overlay configs (JSON or TOML; TOML via tomllib on Python 3.11+)
  - ${ENV_VAR:-default} expansion in string values (recursively)
  - Deep-merge dicts (overlay wins), lists replace by default (or --merge-lists to concatenate)
  - Query values via dotted paths (e.g., app.db.host) and output JSON
  - Write merged config back to file
Usage:
  python 31.py merge base.toml override.json -o merged.json --merge-lists
  python 31.py get merged.json app.features.beta_enabled
"""
import argparse, json, os, re, sys
from typing import Any, Dict, List, Tuple

try:
    import tomllib  # Python 3.11+
except Exception:
    tomllib = None

ENV_RX = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*) (?::-(.*?) )?\}", re.X)

def load_any(path: str) -> Any:
    if path.endswith(".json"):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    if path.endswith(".toml"):
        if not tomllib:
            raise SystemExit("tomllib not available—TOML requires Python 3.11+")
        with open(path, "rb") as f:
            return tomllib.load(f)
    # Guess JSON fallback
    with open(path, "r", encoding="utf-8") as f:
        txt = f.read().lstrip()
    if txt.startswith("{") or txt.startswith("["):
        return json.loads(txt)
    raise SystemExit(f"Unsupported config format: {path}")

def env_expand(obj: Any) -> Any:
    def repl(m):
        var = m.group(1)
        default = m.group(2) if m.group(2) is not None else ""
        return os.environ.get(var, default)
    if isinstance(obj, dict):
        return {k: env_expand(v) for k,v in obj.items()}
    if isinstance(obj, list):
        return [env_expand(v) for v in obj]
    if isinstance(obj, str):
        # Expand repeatedly until no change (guards against nested)
        prev = None
        cur = obj
        for _ in range(5):
            prev = cur
            cur = ENV_RX.sub(repl, cur)
            if cur == prev:
                break
        return cur
    return obj

def deep_merge(a: Any, b: Any, merge_lists: bool) -> Any:
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            if k in out:
                out[k] = deep_merge(out[k], v, merge_lists)
            else:
                out[k] = v
        return out
    if isinstance(a, list) and isinstance(b, list):
        return (a + b) if merge_lists else b
    return b

def get_path(obj: Any, path: str) -> Any:
    cur = obj
    for part in path.split("."):
        if part.endswith("]"):
            # list index, e.g., servers[0]
            name, idx = part[:-1].split("[", 1)
            if name:
                cur = cur[name]
            cur = cur[int(idx)]
        else:
            cur = cur[part]
    return cur

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_merge = sub.add_parser("merge")
    p_merge.add_argument("base")
    p_merge.add_argument("overlays", nargs="*")
    p_merge.add_argument("-o","--out", required=True)
    p_merge.add_argument("--merge-lists", action="store_true")
    p_merge.add_argument("--expand-env", action="store_true")

    p_get = sub.add_parser("get")
    p_get.add_argument("file")
    p_get.add_argument("path", help="Dotted path; list indexes like arr[0]")

    args = ap.parse_args()
    if args.cmd == "merge":
        cfg = load_any(args.base)
        for ov in args.overlays:
            cfg = deep_merge(cfg, load_any(ov), args.merge_lists)
        if args.expand_env:
            cfg = env_expand(cfg)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        print(f"Wrote {args.out}")
    else:
        data = load_any(args.file)
        val = get_path(data, args.path)
        print(json.dumps(val, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
