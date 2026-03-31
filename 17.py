
"""
17.py — Minimal JWT (HS256) Sign & Verify without external deps.
Features:
  - Create tokens with claims, optional exp/nbf/iat (seconds from now)
  - Verify signature and time-based claims; optional audience/issuer check
  - Prints compact JWT or JSON verification result
Usage:
  # Sign
  python 17.py sign --key secret --claims '{"sub":"123","role":"admin"}' --exp 3600
  # Verify
  python 17.py verify --key secret --token eyJ... --aud myapp --iss me
"""
import argparse, json, hmac, hashlib, time, base64

def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def b64url_decode(s: str) -> bytes:
    pad = '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)

def sign_hs256(secret: str, header: dict, payload: dict) -> str:
    header_b64 = b64url(json.dumps(header, separators=(',',':')).encode())
    payload_b64 = b64url(json.dumps(payload, separators=(',',':')).encode())
    signing_input = (header_b64 + "." + payload_b64).encode()
    sig = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    return header_b64 + "." + payload_b64 + "." + b64url(sig)

def verify_hs256(secret: str, token: str, aud: str=None, iss: str=None) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        return {"ok": False, "error": "malformed"}
    hb, pb, sb = parts
    try:
        header = json.loads(b64url_decode(hb))
        payload = json.loads(b64url_decode(pb))
        sig = b64url_decode(sb)
    except Exception as e:
        return {"ok": False, "error": f"decode_failed: {e}"}
    signing_input = (hb + "." + pb).encode()
    expected = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(sig, expected):
        return {"ok": False, "error": "bad_signature"}
    now = int(time.time())
    if "nbf" in payload and now < int(payload["nbf"]):
        return {"ok": False, "error": "not_before"}
    if "exp" in payload and now >= int(payload["exp"]):
        return {"ok": False, "error": "expired"}
    if aud and payload.get("aud") != aud:
        return {"ok": False, "error": "bad_audience"}
    if iss and payload.get("iss") != iss:
        return {"ok": False, "error": "bad_issuer"}
    return {"ok": True, "header": header, "payload": payload}

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_sign = sub.add_parser("sign")
    p_sign.add_argument("--key", required=True)
    p_sign.add_argument("--claims", required=True, help="JSON string of claims")
    p_sign.add_argument("--exp", type=int, help="Seconds until expiration")
    p_sign.add_argument("--nbf", type=int, help="Seconds until not-before")
    p_sign.add_argument("--iss", help="Issuer to set")
    p_sign.add_argument("--aud", help="Audience to set")

    p_verify = sub.add_parser("verify")
    p_verify.add_argument("--key", required=True)
    p_verify.add_argument("--token", required=True)
    p_verify.add_argument("--aud")
    p_verify.add_argument("--iss")

    args = ap.parse_args()

    if args.cmd == "sign":
        try:
            payload = json.loads(args.claims)
        except json.JSONDecodeError as e:
            raise SystemExit(f"Invalid JSON claims: {e}")
        now = int(time.time())
        payload.setdefault("iat", now)
        if args.exp:
            payload["exp"] = now + args.exp
        if args.nbf:
            payload["nbf"] = now + args.nbf
        if args.iss:
            payload["iss"] = args.iss
        if args.aud:
            payload["aud"] = args.aud
        header = {"alg":"HS256","typ":"JWT"}
        print(sign_hs256(args.key, header, payload))
    else:
        res = verify_hs256(args.key, args.token, args.aud, args.iss)
        print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()
