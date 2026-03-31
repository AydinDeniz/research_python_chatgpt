
"""
95.py — tlsprobe: TLS certificate & cipher scanner (stdlib-only)
Features:
  - Connects to host:port, prints TLS version, cipher, ALPN, and certificate details
  - Extracts subject, issuer, SANs, validity period, and warns about expiry or weak protocols
  - Accepts a host or a file with host:port per line via --from-file
Usage:
  python 95.py example.com:443
  python 95.py --from-file hosts.txt
"""
import argparse, socket, ssl, sys, json
from datetime import datetime
from pathlib import Path

def parse_target(s):
    if ":" in s:
        host, port = s.rsplit(":", 1)
        return host.strip(), int(port)
    return s.strip(), 443

def probe(host, port, timeout=5):
    ctx = ssl.create_default_context()
    # allow TLSv1.2+ (default); we'll capture negotiated version
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ssock:
            cert = ssock.getpeercert()
            info = {
                "tls_version": ssock.version(),
                "cipher": ssock.cipher(),
                "alpn": ssock.selected_alpn_protocol(),
                "servername": ssock.server_hostname,
            }
    # parse cert
    subject = dict(x[0] for x in cert.get("subject", []))
    issuer = dict(x[0] for x in cert.get("issuer", []))
    not_before = datetime.strptime(cert["notBefore"], "%b %d %H:%M:%S %Y %Z")
    not_after = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z")
    san = [v for (k,v) in cert.get("subjectAltName", []) if k.lower() == "dns"]
    days_left = (not_after - datetime.utcnow()).days
    info.update({
        "subject": subject,
        "issuer": issuer,
        "not_before": not_before.isoformat()+"Z",
        "not_after": not_after.isoformat()+"Z",
        "days_until_expiry": days_left,
        "sans": san,
    })
    # warnings
    warns = []
    if days_left <= 30:
        warns.append("Certificate expires soon")
    if info["tls_version"] in ("TLSv1", "TLSv1.1"):
        warns.append("Old TLS version negotiated")
    info["warnings"] = warns
    return info

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", nargs="?")
    ap.add_argument("--from-file")
    args = ap.parse_args()
    targets = []
    if args.from_file:
        targets = [parse_target(line) for line in Path(args.from_file).read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
    elif args.target:
        targets = [parse_target(args.target)]
    else:
        print("Provide target like host:443 or --from-file list"); sys.exit(1)
    results = {}
    for host, port in targets:
        try:
            results[f"{host}:{port}"] = probe(host, port)
        except Exception as e:
            results[f"{host}:{port}"] = {"error": repr(e)}
    print(json.dumps(results, indent=2))

if __name__ == "__main__":
    main()
