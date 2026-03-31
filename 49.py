
"""
49.py — JSON Patch (RFC 6902) apply + diff generator (limited)
Features:
  - Apply a JSON Patch file (list of operations) to a JSON document
  - Supported ops: add, remove, replace, move, copy, test
  - Generate a minimal-ish patch between two JSON files (add/remove/replace only)
  - Paths use JSON Pointer (e.g., "/a/0/b")
Usage:
  python 49.py apply doc.json patch.json -o out.json
  python 49.py diff a.json b.json -o patch.json
"""
import argparse, json
from pathlib import Path

def get_path(doc, ptr, create=False):
    if not ptr or ptr == "/":
        return (None, doc, None)
    parts = ptr.strip("/").split("/")
    cur = doc
    for i, raw in enumerate(parts[:-1]):
        key = raw.replace("~1","/").replace("~0","~")
        if isinstance(cur, list):
            idx = int(key)
            while create and idx >= len(cur):
                cur.append({})
            cur = cur[idx]
        else:
            if create and key not in cur:
                cur[key] = {}
            cur = cur[key]
    last = parts[-1].replace("~1","/").replace("~0","~")
    return cur, cur[last] if (isinstance(cur, dict) and last in cur) or (isinstance(cur, list) and last.isdigit() and int(last) < len(cur)) else None, last

def set_path(doc, ptr, value):
    parent, _, last = get_path(doc, ptr, create=True)
    if isinstance(parent, list):
        if last == "-":
            parent.append(value)
        else:
            parent[int(last)] = value
    else:
        parent[last] = value

def remove_path(doc, ptr):
    parent, _, last = get_path(doc, ptr, create=False)
    if isinstance(parent, list):
        parent.pop(int(last))
    else:
        del parent[last]

def apply_patch(doc, patch):
    for op in patch:
        t = op["op"]; path = op["path"]
        if t == "add":
            set_path(doc, path, op["value"])
        elif t == "remove":
            remove_path(doc, path)
        elif t == "replace":
            set_path(doc, path, op["value"])
        elif t == "move":
            parent, val, last = get_path(doc, op["from"], create=False)
            remove_path(doc, op["from"])
            set_path(doc, path, val)
        elif t == "copy":
            _, val, _ = get_path(doc, op["from"], create=False)
            set_path(doc, path, json.loads(json.dumps(val)))
        elif t == "test":
            _, val, _ = get_path(doc, path, create=False)
            if val != op["value"]:
                raise ValueError(f"test failed at {path}")
        else:
            raise ValueError(f"unsupported op {t}")
    return doc

def diff(a, b, path=""):
    # simple diff: generate replace for changed scalars, add/remove for missing keys, recurse objects/lists
    patch = []
    if isinstance(a, dict) and isinstance(b, dict):
        a_keys = set(a.keys()); b_keys = set(b.keys())
        for k in a_keys - b_keys:
            patch.append({"op":"remove","path": f"{path}/{k}"})
        for k in b_keys - a_keys:
            patch.append({"op":"add","path": f"{path}/{k}","value": b[k]})
        for k in a_keys & b_keys:
            patch += diff(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        # naive: replace when different length or any element differs
        if len(a) != len(b) or any(x != y for x,y in zip(a,b)):
            patch.append({"op":"replace","path": path or "/", "value": b})
    else:
        if a != b:
            patch.append({"op":"replace","path": path or "/", "value": b})
    return patch

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_a = sub.add_parser("apply"); p_a.add_argument("doc"); p_a.add_argument("patch"); p_a.add_argument("-o","--out")
    p_d = sub.add_parser("diff"); p_d.add_argument("a"); p_d.add_argument("b"); p_d.add_argument("-o","--out")
    args = ap.parse_args()

    if args.cmd == "apply":
        doc = json.loads(Path(args.doc).read_text(encoding="utf-8"))
        patch = json.loads(Path(args.patch).read_text(encoding="utf-8"))
        res = apply_patch(doc, patch)
        out = json.dumps(res, indent=2, ensure_ascii=False)
        if args.out: Path(args.out).write_text(out, encoding="utf-8"); print(f"Wrote {args.out}")
        else: print(out)
    else:
        a = json.loads(Path(args.a).read_text(encoding="utf-8"))
        b = json.loads(Path(args.b).read_text(encoding="utf-8"))
        p = diff(a, b, "")
        out = json.dumps(p, indent=2, ensure_ascii=False)
        if args.out: Path(args.out).write_text(out, encoding="utf-8"); print(f"Wrote {args.out}")
        else: print(out)

if __name__ == "__main__":
    main()
