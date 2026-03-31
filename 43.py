
"""
43.py — Tiny JSON Validator (subset of JSON Schema)
Supports:
  - types: object, array, string, number, integer, boolean, null
  - object: required, properties:{name:{type,...}}, additionalProperties (bool)
  - string: minLength, maxLength, pattern
  - number/integer: minimum, maximum
  - array: items:{schema}, minItems, maxItems
  - enum
Usage:
  python 43.py validate data.json schema.json
"""
import argparse, json, re
from pathlib import Path

def is_type(val, t: str):
    if t == "object": return isinstance(val, dict)
    if t == "array": return isinstance(val, list)
    if t == "string": return isinstance(val, str)
    if t == "number": return isinstance(val, (int, float)) and not isinstance(val, bool)
    if t == "integer": return isinstance(val, int) and not isinstance(val, bool)
    if t == "boolean": return isinstance(val, bool)
    if t == "null": return val is None
    return False

def validate(data, schema, path="$"):
    errs = []
    def err(msg): errs.append(f"{path}: {msg}")
    if "type" in schema:
        if not is_type(data, schema["type"]):
            err(f"type mismatch, expected {schema['type']}")
            return errs  # short-circuit

    # enums
    if "enum" in schema:
        if data not in schema["enum"]:
            err(f"value {data!r} not in enum")
    t = schema.get("type")
    if t == "object":
        props = schema.get("properties", {})
        req = schema.get("required", [])
        addl = schema.get("additionalProperties", True)
        for r in req:
            if r not in data:
                err(f"missing required property {r!r}")
        for k, v in data.items():
            if k in props:
                errs.extend(validate(v, props[k], path + "." + k))
            elif addl is False:
                err(f"additional property {k!r} not allowed")
        # ok
    elif t == "string":
        if "minLength" in schema and len(data) < schema["minLength"]:
            err("too short")
        if "maxLength" in schema and len(data) > schema["maxLength"]:
            err("too long")
        if "pattern" in schema:
            if not re.search(schema["pattern"], data):
                err("pattern mismatch")
    elif t in ("number","integer"):
        if "minimum" in schema and data < schema["minimum"]:
            err("below minimum")
        if "maximum" in schema and data > schema["maximum"]:
            err("above maximum")
    elif t == "array":
        if "minItems" in schema and len(data) < schema["minItems"]:
            err("too few items")
        if "maxItems" in schema and len(data) > schema["maxItems"]:
            err("too many items")
        if "items" in schema:
            for i, it in enumerate(data):
                errs.extend(validate(it, schema["items"], path + f"[{i}]"))
    return errs

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("validate")
    p.add_argument("data")
    p.add_argument("schema")
    args = ap.parse_args()

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))
    errs = validate(data, schema)
    if errs:
        print(json.dumps({"ok": False, "errors": errs}, indent=2))
    else:
        print(json.dumps({"ok": True}, indent=2))

if __name__ == "__main__":
    main()
