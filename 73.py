
"""
73.py — urlwatch-lite: Check URLs for changes using ETag/Last-Modified/body hash
Features:
  - Reads URLs (one per line) from a file or args; stores state in .urlwatch.json
  - Uses conditional requests with If-None-Match / If-Modified-Since when possible
  - Reports which URLs changed; writes JSONL history if --history is set
Usage:
  python 73.py urls.txt --history history.jsonl
  python 73.py https://example.com https://example.org
"""
import argparse, hashlib, json, time, urllib.request, urllib.error, email.utils
from pathlib import Path

def fetch(url, etag=None, lastmod=None, timeout=15):
    req = urllib.request.Request(url, method="GET")
    if etag: req.add_header("If-None-Match", etag)
    if lastmod: req.add_header("If-Modified-Since", lastmod)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            headers = {k.lower(): v for k,v in resp.getheaders()}
            return resp.status, headers, body
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return 304, {}, b""
        return e.code, {}, b""
    except Exception:
        return None, {}, b""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+", help="URLs or a file with one URL per line (use --from-file)")
    ap.add_argument("--from-file", action="store_true")
    ap.add_argument("--state", default=".urlwatch.json")
    ap.add_argument("--history")
    args = ap.parse_args()
    urls = []
    if args.from_file:
        urls = [u.strip() for u in Path(args.urls[0]).read_text(encoding="utf-8").splitlines() if u.strip()]
    else:
        urls = args.urls
    state = {}
    sp = Path(args.state)
    if sp.exists():
        try:
            state = json.loads(sp.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    changed = []
    for url in urls:
        meta = state.get(url, {})
        status, headers, body = fetch(url, meta.get("etag"), meta.get("last_modified"))
        if status == 304:
            print(f"{url}: not modified")
            continue
        if status and 200 <= status < 400:
            etag = headers.get("etag")
            last = headers.get("last-modified")
            h = hashlib.sha256(body).hexdigest()
            if meta.get("hash") and meta["hash"] != h:
                print(f"{url}: CHANGED")
                changed.append(url)
            elif meta.get("hash") is None:
                print(f"{url}: NEW")
            else:
                print(f"{url}: fetched (no change)")
            state[url] = {"etag": etag, "last_modified": last, "hash": h, "ts": int(time.time())}
            if args.history:
                Path(args.history).open("a", encoding="utf-8").write(json.dumps({"url": url, "ts": int(time.time()), "hash": h})+"\n")
        else:
            print(f"{url}: error status {status}")
    sp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    if changed:
        print("Changed URLs:")
        for u in changed: print("  ", u)

if __name__ == "__main__":
    main()
