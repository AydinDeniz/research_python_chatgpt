
"""
96.py — ymlmini: Minimal YAML subset parser/emitter (stdlib-only)
Supported YAML subset (sufficient for many config files):
  - Mappings (dicts) with indentation-based structure, "key: value" pairs
  - Sequences (lists) with dash prefix "- item" or "- key: value" for dict entries
  - Scalars: strings, ints, floats, booleans (true/false), null, quoted strings ("...")
  - Multiline with "|" (literal) and ">" (folded)
  - Comments starting with "#" (ignored unless in quotes)
Limitations:
  - No anchors/aliases, tags, complex flow collections, timestamps, advanced escaping
CLI:
  - parse:  print parsed JSON for a YAML file
  - emit:   re-emit YAML from a JSON file (or stdin with "-")
Usage:
  python 96.py parse config.yml
  python 96.py emit config.json > out.yml
"""
import argparse, json, re, sys
from dataclasses import dataclass
from pathlib import Path

BOOLS = {"true": True, "false": False, "on": True, "off": False, "yes": True, "no": False, "null": None, "~": None}

@dataclass
class Token:
    indent: int
    kind: str   # "pair", "seq", "lit", "fold", "blank"
    key: str = None
    value: str = None

def strip_comment(line):
    in_quote = False
    esc = False
    out = []
    for ch in line:
        if ch == '"' and not esc:
            in_quote = not in_quote
        if ch == "#" and not in_quote:
            break
        esc = (ch == "\\") and not esc
        out.append(ch)
    return "".join(out).rstrip()

def lex_line(line):
    raw = line.rstrip("\n")
    if not raw.strip():
        return Token(indent=len(raw) - len(raw.lstrip(" ")), kind="blank")
    s = strip_comment(raw)
    indent = len(s) - len(s.lstrip(" "))
    s = s[indent:]
    if s.startswith("- "):
        # sequence item
        body = s[2:]
        if ":" in body and not body.strip().startswith('"'):
            # could be "- key: value"
            m = re.match(r"([^:]+):\s*(.*)$", body)
            if m:
                return Token(indent=indent, kind="seqpair", key=m.group(1).strip(), value=m.group(2).strip())
        return Token(indent=indent, kind="seq", value=body.strip())
    # multiline indicators
    m = re.match(r"([^:]+):\s*(\|\+?|>\+?)\s*$", s)
    if m:
        return Token(indent=indent, kind="block", key=m.group(1).strip(), value=m.group(2))
    # regular pair
    if ":" in s:
        k, v = s.split(":", 1)
        return Token(indent=indent, kind="pair", key=k.strip(), value=v.strip())
    # bare scalar (rare at top-level)
    return Token(indent=indent, kind="scalar", value=s.strip())

def parse_scalar(text):
    if text == "": return ""
    if text.startswith('"') and text.endswith('"'):
        # simple escapes
        body = text[1:-1]
        body = body.replace("\n", "\n").replace("\t", "\t").replace('\"','"').replace("\\","\\")
        return body
    if text.startswith("'") and text.endswith("'"):
        return text[1:-1]
    t = text.strip()
    lo = t.lower()
    if lo in BOOLS:
        return BOOLS[lo]
    # number?
    try:
        if re.fullmatch(r"[+-]?\d+", t):
            return int(t)
        if re.fullmatch(r"[+-]?(?:\d*\.\d+|\d+\.\d*)(?:[eE][+-]?\d+)?", t):
            return float(t)
    except Exception:
        pass
    return t

def parse_block(lines, start_idx, base_indent, style):
    # style: "|" literal (preserve newlines), ">" folded (convert newlines to spaces, preserve paragraph breaks)
    buf = []
    i = start_idx
    while i < len(lines):
        tok = lex_line(lines[i])
        if tok.kind == "blank":
            buf.append("")
            i += 1
            continue
        if tok.indent <= base_indent:
            break
        # capture raw without leading indentation beyond base+2 (YAML spec uses indent+1, we allow >=1)
        raw = lines[i].rstrip("\n")
        raw_content = raw[base_indent+1:] if len(raw) > base_indent+1 else ""
        buf.append(raw_content)
        i += 1
    text = "\n".join(buf)
    if style.startswith("|"):
        return text, i
    # folded
    out = []
    for para in text.split("\n\n"):
        out.append(" ".join([ln.strip() for ln in para.split("\n")]))
    return "\n\n".join(out), i

def parse_yaml(text):
    lines = text.splitlines()
    stack = []  # (indent, container); container is dict or list
    root = None
    i = 0
    while i < len(lines):
        tok = lex_line(lines[i])
        if tok.kind == "blank":
            i += 1; continue
        # unwind stack
        while stack and tok.indent < stack[-1][0]:
            stack.pop()
        if tok.kind == "block":
            value, i2 = parse_block(lines, i+1, tok.indent, tok.value)
            node = parse_scalar(f'"{value.replace("\\","\\\\").replace("\n","\\n").replace('"','\\\"\')}"')
            if not stack:
                root = {} if root is None else root
                root[tok.key] = node
                stack.append((tok.indent, root))
            else:
                cont = stack[-1][1]
                if isinstance(cont, dict):
                    cont[tok.key] = node
                elif isinstance(cont, list):
                    cont.append({tok.key: node})
            i = i2
            continue
        if tok.kind == "pair":
            val = tok.value
            if val == "":
                # start nested mapping
                node = {}
                target = node
            else:
                node = parse_scalar(val)
                target = None
            if not stack:
                if root is None: root = {}
                root[tok.key] = node if target is None else {}
                cont = root
            else:
                cont = stack[-1][1]
                if isinstance(cont, dict):
                    cont[tok.key] = node if target is None else {}
                else:
                    obj = {tok.key: (node if target is None else {})}
                    cont.append(obj)
                    cont = obj
            if target is None:
                # scalar done
                pass
            else:
                # push new mapping
                if isinstance(cont, dict):
                    stack.append((tok.indent, cont))
                else:
                    stack.append((tok.indent, cont[tok.key]))
            i += 1; continue
        if tok.kind == "seqpair":
            # list item that's a dict with one pair, may be nested
            obj = {tok.key: parse_scalar(tok.value) if tok.value else {}}
            if not stack:
                root = [obj]; stack.append((tok.indent, root)); i += 1; continue
            cont = stack[-1][1]
            if isinstance(cont, list):
                cont.append(obj)
            elif isinstance(cont, dict):
                # turn missing key into list? ambiguous; append to a special key "_"
                cont.setdefault("_", []).append(obj)
            # if nested mapping expected
            if tok.value == "":
                stack.append((tok.indent, obj[tok.key]))
            i += 1; continue
        if tok.kind == "seq":
            val = parse_scalar(tok.value) if tok.value != "" else None
            if not stack:
                root = []; stack.append((tok.indent, root))
            cont = stack[-1][1]
            if isinstance(cont, list):
                cont.append({} if val is None else val)
                if val is None:
                    # start nested block for this list item
                    stack.append((tok.indent, cont[-1]))
            elif isinstance(cont, dict):
                cont.setdefault("_", []).append({} if val is None else val)
                if val is None:
                    stack.append((tok.indent, cont["_"][-1]))
            i += 1; continue
        if tok.kind == "scalar":
            # attach as a value to a virtual key "value" if at root/list
            val = parse_scalar(tok.value)
            if not stack:
                root = val
            else:
                cont = stack[-1][1]
                if isinstance(cont, list):
                    cont.append(val)
                elif isinstance(cont, dict):
                    cont["value"] = val
            i += 1; continue
        i += 1
    return root

# Emitter (very basic, sufficient for the subset above)
def emit_scalar(x):
    if x is None: return "null"
    if isinstance(x, bool): return "true" if x else "false"
    if isinstance(x, (int, float)): return str(x)
    s = str(x)
    if re.search(r"[:#\n\-]|^\s|\s$", s):
        s = s.replace("\\","\\\\").replace('"','\\\"')
        return f'"{s}"'
    return s

def emit_yaml(obj, indent=0):
    sp = " " * indent
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                out.append(f"{sp}{k}:")
                out.extend(emit_yaml(v, indent+2))
            else:
                out.append(f"{sp}{k}: {emit_scalar(v)}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                out.append(f"{sp}-")
                out.extend(emit_yaml(item, indent+2))
            else:
                out.append(f"{sp}- {emit_scalar(item)}")
    else:
        out.append(f"{sp}{emit_scalar(obj)}")
    return out

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("parse"); p1.add_argument("yml")
    p2 = sub.add_parser("emit"); p2.add_argument("jsonfile")
    args = ap.parse_args()
    if args.cmd == "parse":
        data = parse_yaml(Path(args.yml).read_text(encoding="utf-8"))
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        if args.jsonfile == "-":
            data = json.loads(sys.stdin.read())
        else:
            data = json.loads(Path(args.jsonfile).read_text(encoding="utf-8"))
        print("\n".join(emit_yaml(data)))

if __name__ == "__main__":
    main()
