
"""
54.py — JWT HS256 Sign/Verify (testing utility)
Features:
  - Create and verify JSON Web Tokens using HMAC-SHA256 (HS256)
  - Set standard claims: iss, sub, aud, iat, exp (exp in seconds from now)
  - Deterministic base64url encoding without padding; clock skew tolerance for verify
Usage:
  python 54.py sign --secret secret123 --claims '{"sub":"alice","exp":3600}'
  python 54.py verify --secret secret123 --jwt "<token>" --leeway 30
"""
import argparse, base64, hashlib, hmac, json, time

def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def b64url_decode(s: str) -> bytes:
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + pad)

def sign(secret: str, claims: dict) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    if "iat" not in claims:
        claims["iat"] = now
    if "exp" in claims and isinstance(claims["exp"], (int, float)) and claims["exp"] < 10_000:
        # treat as seconds from now if a small number
        claims["exp"] = now + int(claims["exp"])
    head = b64url(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    pay = b64url(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    data = f"{head}.{pay}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), data, hashlib.sha256).digest()
    return f"{head}.{pay}.{b64url(sig)}"

def verify(secret: str, token: str, leeway: int = 0) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("invalid token")
    head_b, pay_b, sig_b = parts
    data = f"{head_b}.{pay_b}".encode("ascii")
    sig = b64url_decode(sig_b)
    exp_sig = hmac.new(secret.encode("utf-8"), data, hashlib.sha256).digest()
    if not hmac.compare_digest(sig, exp_sig):
        raise ValueError("signature mismatch")
    header = json.loads(b64url_decode(head_b))
    payload = json.loads(b64url_decode(pay_b))
    now = int(time.time())
    if "nbf" in payload and now + leeway < int(payload["nbf"]):
        raise ValueError("token not yet valid")
    if "exp" in payload and now - leeway > int(payload["exp"]):
        raise ValueError("token expired")
    return {"header": header, "payload": payload, "ok": True}

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sign"); s.add_argument("--secret", required=True); s.add_argument("--claims", required=True)
    v = sub.add_parser("verify"); v.add_argument("--secret", required=True); v.add_argument("--jwt", required=True); v.add_argument("--leeway", type=int, default=0)
    args = ap.parse_args()

    if args.cmd == "sign":
        claims = json.loads(args.claims)
        print(sign(args.secret, claims))
    else:
        res = verify(args.secret, args.jwt, args.leeway)
        print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()
