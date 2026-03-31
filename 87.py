
"""
87.py — ini-merge: Merge/overlay INI (configparser) files, validate keys, and diff
Features:
  - Merge multiple INI files in order; later files override earlier ones
  - --require section.key to assert presence; --drop to remove keys; --only to keep subset
  - Outputs merged INI; --diff shows changes from base; --json emits JSON
Usage:
  python 87.py base.ini override.ini --require core.timeout db.host --diff
"""
import argparse, configparser, io, json, sys
from pathlib import Path

def load_ini(path: Path):
    cp = configparser.ConfigParser(interpolation=None)
    with open(path, "r", encoding="utf-8") as f:
        cp.read_file(f)
    return cp

def to_dict(cp):
    return {s: {k: v for k, v in cp[s].items()} for s in cp.sections()}

def from_dict(d):
    cp = configparser.ConfigParser(interpolation=None)
    for s, kv in d.items():
        cp.add_section(s)
        for k, v in kv.items():
            cp.set(s, k, v)
    return cp

def merge_dicts(dicts):
    out = {}
    for d in dicts:
        for s, kv in d.items():
            out.setdefault(s, {})
            out[s].update(kv)
    return out

def diff(a, b):
    changes = {"added": {}, "removed": {}, "updated": {}}
    for s in b.keys() - a.keys():
        changes["added"][s] = b[s]
    for s in a.keys() - b.keys():
        changes["removed"][s] = a[s]
    for s in a.keys() & b.keys():
        ak = a[s]; bk = b[s]
        for k in bk.keys() - ak.keys():
            changes["added"].setdefault(s, {})[k] = bk[k]
        for k in ak.keys() - bk.keys():
            changes["removed"].setdefault(s, {})[k] = ak[k]
        for k in ak.keys() & bk.keys():
            if ak[k] != bk[k]:
                changes["updated"].setdefault(s, {})[k] = {"from": ak[k], "to": bk[k]}
    return changes

def write_ini(cp, path_or_stdout):
    buf = io.StringIO()
    cp.write(buf)
    text = buf.getvalue()
    if path_or_stdout == "-":
        sys.stdout.write(text)
    else:
        Path(path_or_stdout).write_text(text, encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", help="INI files to merge in order")
    ap.add_argument("--out", default="-")
    ap.add_argument("--json", action="store_true", help="Emit JSON instead of INI")
    ap.add_argument("--require", nargs="*", default=[])
    ap.add_argument("--drop", nargs="*", default=[])
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--diff", action="store_true")
    args = ap.parse_args()

    dicts = [to_dict(load_ini(Path(p))) for p in args.files]
    base = dicts[0]; merged = merge_dicts(dicts)

    # apply only/drop
    if args.only:
        keep = {}
        for spec in args.only:
            sec, key = spec.split(".", 1) if "." in spec else (spec, None)
            if key is None:
                if sec in merged: keep[sec] = merged[sec]
            else:
                if sec in merged and key in merged[sec]:
                    keep.setdefault(sec, {})[key] = merged[sec][key]
        merged = keep
    for spec in args.drop:
        sec, key = spec.split(".", 1) if "." in spec else (spec, None)
        if key is None:
            merged.pop(sec, None)
        else:
            if sec in merged: merged[sec].pop(key, None)

    # validate require
    missing = []
    for spec in args.require:
        sec, key = spec.split(".", 1) if "." in spec else (spec, None)
        if key is None:
            if sec not in merged: missing.append(spec)
        else:
            if sec not in merged or key not in merged[sec]: missing.append(spec)
    if missing:
        print("Missing required:", ", ".join(missing)); sys.exit(2)

    if args.json:
        out_text = json.dumps(merged, indent=2)
        (sys.stdout if args.out == "-" else open(args.out, "w", encoding="utf-8")).write(out_text)
    else:
        cp = from_dict(merged)
        write_ini(cp, args.out)

    if args.diff:
        changes = diff(base, merged)
        sys.stderr.write(json.dumps(changes, indent=2) + "\n")

if __name__ == "__main__":
    main()
