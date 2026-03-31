
"""
15.py — Static File Server with ETag, Range, and Gzip (on the fly)
Features:
  - Serves a directory (default .) over HTTP
  - Strong ETag (sha256) per file; If-None-Match support
  - Range requests (partial content)
  - Optional gzip compression for text types if client accepts it
  - Basic directory index
Usage:
  python 15.py --port 8000 --root ./public
"""
import http.server, socketserver, mimetypes, hashlib, gzip, io, argparse
from pathlib import Path

def etag_for(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1<<20), b""):
            h.update(chunk)
    return '"' + h.hexdigest() + '"'

class StaticHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, directory=None, **kw):
        super().__init__(*a, directory=directory, **kw)

    def send_head(self):
        path = self.translate_path(self.path)
        fpath = Path(path)
        if fpath.is_dir():
            return self.list_directory(path)
        if not fpath.exists():
            self.send_error(404, "File not found")
            return None

        et = etag_for(fpath)
        inm = self.headers.get("If-None-Match")
        if inm and inm == et:
            self.send_response(304)
            self.send_header("ETag", et)
            self.end_headers()
            return None

        ctype = self.guess_type(path) or "application/octet-stream"
        cenc = None
        data = fpath.read_bytes()
        total_len = len(data)
        rng = self.headers.get("Range")
        start, end = 0, total_len - 1
        status = 200
        headers = {}
        if rng and rng.startswith("bytes="):
            try:
                spec = rng.split("=",1)[1]
                a,b = spec.split("-",1)
                if a: start = int(a)
                if b: end = int(b)
                if end >= total_len: end = total_len - 1
                if start > end: start, end = 0, total_len - 1
                data = data[start:end+1]
                status = 206
                headers["Content-Range"] = f"bytes {start}-{end}/{total_len}"
            except Exception:
                pass

        if "gzip" in (self.headers.get("Accept-Encoding") or "") and (ctype.startswith("text/") or ctype in {"application/json","application/javascript"}):
            buf = io.BytesIO()
            with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
                gz.write(data)
            data = buf.getvalue()
            cenc = "gzip"

        self.send_response(status)
        self.send_header("Content-type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("ETag", et)
        if cenc:
            self.send_header("Content-Encoding", cenc)
        for k,v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        return io.BytesIO(data)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--root", default=".")
    args = ap.parse_args()

    Handler = lambda *a, **kw: StaticHandler(*a, directory=args.root, **kw)
    with socketserver.TCPServer(("", args.port), Handler) as httpd:
        print(f"Serving {Path(args.root).resolve()} on port {args.port}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")

if __name__ == "__main__":
    main()
