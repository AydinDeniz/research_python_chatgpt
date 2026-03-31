
"""
50.py — Synthetic Data Generator from JSON Schema-like spec
Features:
  - Reads a schema JSON describing fields and generators, emits JSONL or CSV
  - Supported generators: seq(start,step), int(min,max), float(min,max,prec), choice(list), text(len), uuid4(),
    date(start,end,fmt), email(user_dom), regex(simple char classes), join(format)
  - Deterministic with --seed; can reference previous fields in join via {field}
Example schema:
  {
    "count": 1000, "format": "jsonl",
    "fields": {
      "id": {"gen":"seq","start":1,"step":1},
      "age": {"gen":"int","min":18,"max":90},
      "name": {"gen":"choice","values":["Alice","Bob","Carol"]},
      "email": {"gen":"email","user":"{name}","domain":"example.com"}
    }
  }
Usage:
  python 50.py schema.json -o out.jsonl --seed 42
"""
import argparse, csv, json, random, re, string, uuid
from pathlib import Path
from datetime import datetime, timedelta

def gen_value(spec, ctx, rnd):
    g = spec.get("gen")
    if g == "seq":
        cur = ctx.setdefault("_seq", {}).setdefault(id(spec), spec.get("start", 0))
        step = spec.get("step", 1)
        ctx["_seq"][id(spec)] = cur + step
        return cur
    if g == "int":
        return rnd.randint(spec.get("min", 0), spec.get("max", 100))
    if g == "float":
        prec = spec.get("prec", 2)
        val = rnd.uniform(spec.get("min", 0.0), spec.get("max", 1.0))
        return round(val, prec)
    if g == "choice":
        vals = spec.get("values", [])
        return rnd.choice(vals) if vals else None
    if g == "text":
        n = spec.get("len", 12)
        alphabet = string.ascii_letters + string.digits
        return "".join(rnd.choice(alphabet) for _ in range(n))
    if g == "uuid4":
        return str(uuid.uuid4())
    if g == "date":
        fmt = spec.get("fmt", "%Y-%m-%d")
        start = datetime.fromisoformat(spec.get("start", "2000-01-01"))
        end = datetime.fromisoformat(spec.get("end", "2025-01-01"))
        delta = (end - start).days
        d = start + timedelta(days=rnd.randint(0, max(0, delta)))
        return d.strftime(fmt)
    if g == "email":
        user = spec.get("user", "user")
        dom = spec.get("domain", "example.com")
        user = format_join(user, ctx)
        dom = format_join(dom, ctx)
        base = re.sub(r"[^a-zA-Z0-9._+-]", "", user).lower()
        return f"{base}@{dom}"
    if g == "regex":
        # very simple generator: supports classes like [a-z], digits \d, '.' as any letter
        pat = spec.get("pattern", "[a-z]{8}")
        return regex_generate(pat, rnd)
    if g == "join":
        return format_join(spec.get("fmt", "{id}"), ctx)
    return None

def format_join(fmt: str, ctx: dict):
    out = fmt
    for k, v in ctx.items():
        if k.startswith("_"): continue
        out = out.replace("{"+k+"}", str(v))
    return out

def regex_generate(pat: str, rnd):
    # Support literals, '.', '\d', classes [a-b0-9], quantifiers {n} or {n,m}, '+', '*','?'
    i = 0
    out = []
    while i < len(pat):
        ch = pat[i]
        if ch == "\\":
            i += 1; out.append(_regex_token(pat[i], rnd))
        elif ch == "[":
            j = pat.find("]", i+1); cls = pat[i+1:j]; i = j
            out.append(_class_sample(cls, rnd))
        elif ch == ".":
            out.append(_class_sample("a-zA-Z0-9", rnd))
        elif ch in "+*?{":
            # quantifiers apply to previous token; implement minimal support by repeating last char
            token = out.pop() if out else ""
            if ch == "+":
                out.append(token + "".join(_repeat_token(token, rnd, 1, 4)))
            elif ch == "*":
                out.append("".join(_repeat_token(token, rnd, 0, 4)))
            elif ch == "?":
                out.append(token if rnd.random() < 0.5 else "")
            else:  # {n} or {n,m}
                j = pat.find("}", i)
                body = pat[i+1:j]; i = j
                if "," in body:
                    a,b = body.split(",",1); a=int(a or 0); b=int(b or a+4)
                else:
                    a=b=int(body)
                out.append(token + "".join(_repeat_token(token, rnd, max(0,a-1), max(a,b)-1)))
        else:
            out.append(ch)
        i += 1
    return "".join(out)

def _regex_token(ch, rnd):
    if ch == "d": return str(rnd.randint(0,9))
    return ch

def _class_sample(spec, rnd):
    chars = []
    i = 0
    while i < len(spec):
        if i+2 < len(spec) and spec[i+1] == "-":
            a,b = spec[i], spec[i+2]
            chars += [chr(x) for x in range(ord(a), ord(b)+1)]
            i += 3
        else:
            chars.append(spec[i]); i += 1
    return rnd.choice(chars) if chars else ""

def _repeat_token(token, rnd, lo, hi):
    n = rnd.randint(lo, hi)
    return [token for _ in range(n)]

def generate(schema_path: Path, out_path: Path | None, seed: int | None):
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    fmt = schema.get("format", "jsonl")
    count = int(schema.get("count", 100))
    rnd = random.Random(seed if seed is not None else 12345)
    fields = schema.get("fields", {})
    rows = []
    for _ in range(count):
        ctx = {}
        for name, spec in fields.items():
            ctx[name] = gen_value(spec, ctx, rnd)
        rows.append(ctx)
    if fmt == "jsonl":
        if out_path:
            with out_path.open("w", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"Wrote {len(rows)} lines to {out_path}")
        else:
            for r in rows:
                print(json.dumps(r, ensure_ascii=False))
    elif fmt == "csv":
        import csv
        headers = list(fields.keys())
        if out_path:
            with out_path.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f); w.writerow(headers)
                for r in rows: w.writerow([r.get(h,"") for h in headers])
            print(f"Wrote {len(rows)} rows to {out_path}")
        else:
            w = csv.writer(sys.stdout); w.writerow(headers)
            for r in rows: w.writerow([r.get(h,"") for h in headers])
    else:
        raise SystemExit("format must be 'jsonl' or 'csv'")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("schema")
    ap.add_argument("-o","--out")
    ap.add_argument("--seed", type=int)
    args = ap.parse_args()
    generate(Path(args.schema), Path(args.out) if args.out else None, args.seed)

if __name__ == "__main__":
    main()
