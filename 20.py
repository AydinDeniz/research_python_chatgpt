
"""
20.py — Simple HTTP client CLI (GET/POST) with headers, JSON, retries, and timing.
Features:
  - GET/POST with query or JSON body
  - Custom headers/file download
  - Retries with exponential backoff
  - Prints status, headers, and writes body to file (optional)
Usage:
  python 20.py get https://httpbin.org/get -H "X-Test: 1"
  python 20.py post https://httpbin.org/post --json '{"hello":"world"}' -o out.json
"""
import argparse, json, time, urllib.request, urllib.error, urllib.parse, sys

def parse_headers(hlist):
    headers = {}
    for h in hlist or []:
        if ":" not in h:
            raise SystemExit(f"Bad header: {h}")
        k, v = h.split(":", 1)
        headers[k.strip()] = v.strip()
    return headers

def request_with_retries(method, url, headers=None, data=None, retries=2, timeout=20):
    last_err = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=headers or {}, method=method.upper())
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                return resp.status, dict(resp.getheaders()), body
        except urllib.error.HTTPError as e:
            # HTTPError is also a response; capture body
            body = e.read()
            return e.code, dict(e.headers.items()), body
        except Exception as e:
            last_err = e
            # backoff
            if attempt < retries:
                delay = min(2 ** attempt, 5)
                time.sleep(delay)
            else:
                raise
    raise last_err

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_get = sub.add_parser("get")
    p_get.add_argument("url")
    p_get.add_argument("-H","--header", action="append", help="Header lines 'Key: Value'")
    p_get.add_argument("-o","--out", help="Write body to file")

    p_post = sub.add_parser("post")
    p_post.add_argument("url")
    p_post.add_argument("-H","--header", action="append")
    p_post.add_argument("--json", help="JSON string to POST")
    p_post.add_argument("--data", help="Raw data to POST")
    p_post.add_argument("-o","--out", help="Write body to file")

    args = ap.parse_args()

    if args.cmd == "get":
        headers = parse_headers(args.header)
        t0 = time.perf_counter()
        status, resp_headers, body = request_with_retries("GET", args.url, headers=headers)
        dt = (time.perf_counter() - t0) * 1000
    else:
        headers = parse_headers(args.header)
        data = None
        if args.json and args.data:
            raise SystemExit("Use --json or --data, not both")
        if args.json:
            data = json.dumps(json.loads(args.json)).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        elif args.data:
            data = args.data.encode("utf-8")
            headers.setdefault("Content-Type", "application/octet-stream")
        t0 = time.perf_counter()
        status, resp_headers, body = request_with_retries("POST", args.url, headers=headers, data=data)
        dt = (time.perf_counter() - t0) * 1000

    print(f"Status: {status}")
    print(f"Time: {dt:.2f} ms")
    for k, v in resp_headers.items():
        print(f"{k}: {v}")
    if args.out:
        with open(args.out, "wb") as f:
            f.write(body)
        print(f"Body written to {args.out}")
    else:
        # Print as text if decodable and not too binary-ish
        try:
            txt = body.decode("utf-8")
            print()
            print(txt)
        except UnicodeDecodeError:
            print("\n(Binary body; use -o to save)")

if __name__ == "__main__":
    main()
