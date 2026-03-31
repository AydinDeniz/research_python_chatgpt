
"""
81.py — jwt-lite: Create/verify/decode JWTs (HS256 only, stdlib-only)
Features:
  - encode: HS256 signing of JSON payloads with optional header fields (kid, typ)
  - verify: signature + exp/nbf/iat validation (clock skew allowed via --leeway)
  - decode: pretty-print header & payload without verifying (use --no-verify with care)
  - Supports JSON input via file path or inline JSON; supports UNIX time claims
Usage:
  # Encode
  python 81.py encode --secret "mysecret" --payload '{"sub":"123","exp":1893456000}' --kid key1
  # Decode without verify
  python 81.py decode eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9... --no-verify
  # Verify
  python 81.py verify TOKEN --secret file:secret.txt --leeway 60
"""
import argparse, base64, hashlib, hmac, json, time, sys
from pathlib import Path

def b64url_encode(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")

def b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode((s + pad).encode("ascii"))

def json_load(s: str):
    if s.startswith("file:"):
        return json.loads(Path(s[5:]).read_text(encoding="utf-8"))
    try:
        return json.loads(s)
    except Exception:
        return json.loads(Path(s).read_text(encoding="utf-8"))

def sign_hs256(header: dict, payload: dict, secret: bytes) -> str:
    h = b64url_encode(json.dumps(header, separators=(",",":"), sort_keys=True).encode("utf-8"))
    p = b64url_encode(json.dumps(payload, separators=(",",":"), sort_keys=True).encode("utf-8"))
    mac = hmac.new(secret, msg=f"{h}.{p}".encode("ascii"), digestmod=hashlib.sha256).digest()
    return f"{h}.{p}.{b64url_encode(mac)}"

def parse_jwt(token: str):
    parts = token.split(".")
    if len(parts) != 3: raise SystemExit("Invalid JWT format (expected 3 parts)")
    h = json.loads(b64url_decode(parts[0]))
    p = json.loads(b64url_decode(parts[1]))
    sig = parts[2]
    return h, p, sig, parts[0]+"."+parts[1]

def verify(token: str, secret: bytes, leeway: int = 0):
    h, p, sig, signing_input = parse_jwt(token)
    if h.get("alg") != "HS256":
        raise SystemExit(f"Unsupported alg: {h.get('alg')} (only HS256)")
    mac = hmac.new(secret, msg=signing_input.encode("ascii"), digestmod=hashlib.sha256).digest()
    good = hmac.compare_digest(b64url_encode(mac), sig)
    if not good:
        raise SystemExit("Signature verification failed")
    now = int(time.time())
    if "exp" in p and now > int(p["exp"]) + leeway:
        raise SystemExit("Token expired")
    if "nbf" in p and now + leeway < int(p["nbf"]):
        raise SystemExit("Token not yet valid (nbf)")
    if "iat" in p and now + leeway < int(p["iat"]) - leeway:
        raise SystemExit("Token issued in the future (iat)")
    return h, p

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_e = sub.add_parser("encode")
    p_e.add_argument("--secret", required=True, help='Secret, or "file:path" to read from file')
    p_e.add_argument("--payload", required=True, help='Inline JSON or file path or "file:path"')
    p_e.add_argument("--kid"); p_e.add_argument("--typ", default="JWT")
    p_v = sub.add_parser("verify"); p_v.add_argument("token"); p_v.add_argument("--secret", required=True); p_v.add_argument("--leeway", type=int, default=0)
    p_d = sub.add_parser("decode"); p_d.add_argument("token"); p_d.add_argument("--no-verify", action="store_true"); p_d.add_argument("--secret")
    args = ap.parse_args()

    if args.cmd == "encode":
        secret = args.secret[5:].encode("utf-8") if args.secret.startswith("file:") else args.secret.encode("utf-8")
        payload = json_load(args.payload)
        header = {"alg":"HS256","typ":args.typ}
        if args.kid: header["kid"] = args.kid
        print(sign_hs256(header, payload, secret))
    elif args.cmd == "verify":
        secret = args.secret[5:].encode("utf-8") if args.secret.startswith("file:") else args.secret.encode("utf-8")
        h, p = verify(args.token, secret, args.leeway)
        print(json.dumps({"header":h,"payload":p}, indent=2))
    else:
        h, p, _, _ = parse_jwt(args.token)
        if args.no-verify:
            print(json.dumps({"header":h,"payload":p}, indent=2))
        else:
            if not args.secret: raise SystemExit("--secret required unless --no-verify")
            secret = args.secret[5:].encode("utf-8") if args.secret.startswith("file:") else args.secret.encode("utf-8")
            h2, p2 = verify(args.token, secret)
            print(json.dumps({"header":h2,"payload":p2}, indent=2))

if __name__ == "__main__":
    main()
