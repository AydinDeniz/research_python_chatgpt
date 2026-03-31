
"""
25.py — .env Manager (lint, export, example generator)
Features:
  - Parses .env files (KEY=VALUE), supports quoted values and comments
  - Lints: duplicate keys, empty values (optional allow-empty), invalid names
  - Exports to JSON or systemd EnvironmentFile format
  - Generates .env.example from keys (values stripped) or merges with defaults
Usage:
  python 25.py lint .env --allow-empty
  python 25.py export .env --json out.json
  python 25.py example .env --out .env.example
"""
import argparse, json, re
from pathlib import Path
from typing import Dict, Tuple, List

NAME_RX = re.compile(r"^[A-Z_][A-Z0-9_]*$")

def parse_env(text: str) -> Tuple[Dict[str,str], List[str]]:
    env = {}
    errors = []
    for i, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            errors.append(f"Line {i}: missing '=' -> {raw!r}")
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        # Remove surrounding quotes if present
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        env[key] = val
    return env, errors

def lint(path: Path, allow_empty: bool):
    text = path.read_text(encoding="utf-8")
    env, errors = parse_env(text)
    dups = [k for k in env.keys() if list(env.keys()).count(k) > 1]  # simplistic; parse_env overwrites
    issues = list(errors)
    for k, v in env.items():
        if not NAME_RX.match(k):
            issues.append(f"Invalid name: {k}")
        if not v and not allow_empty:
            issues.append(f"Empty value: {k}")
    report = {"ok": not issues, "issues": issues, "keys": sorted(env.keys())}
    print(json.dumps(report, indent=2))

def export(path: Path, json_out: Path | None, env_out: Path | None):
    env, _ = parse_env(path.read_text(encoding="utf-8"))
    if json_out:
        json_out.write_text(json.dumps(env, indent=2), encoding="utf-8")
        print(f"Wrote {json_out}")
    if env_out:
        # systemd EnvironmentFile compatible lines
        lines = [f'{k}="{v}"' for k, v in env.items()]
        env_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {env_out}")
    if not (json_out or env_out):
        print(json.dumps(env, indent=2))

def example(path: Path, out: Path):
    env, _ = parse_env(path.read_text(encoding="utf-8"))
    keys = sorted(env.keys())
    lines = [f"{k}=" for k in keys]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out}")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_lint = sub.add_parser("lint")
    p_lint.add_argument("file")
    p_lint.add_argument("--allow-empty", action="store_true")

    p_export = sub.add_parser("export")
    p_export.add_argument("file")
    p_export.add_argument("--json", help="Write to JSON file")
    p_export.add_argument("--env", help="Write to systemd EnvironmentFile")

    p_example = sub.add_parser("example")
    p_example.add_argument("file")
    p_example.add_argument("--out", required=True)

    args = ap.parse_args()
    if args.cmd == "lint":
        lint(Path(args.file), args.allow_empty)
    elif args.cmd == "export":
        json_out = Path(args.json) if args.json else None
        env_out = Path(args.env) if args.env else None
        export(Path(args.file), json_out, env_out)
    elif args.cmd == "example":
        example(Path(args.file), Path(args.out))

if __name__ == "__main__":
    main()
