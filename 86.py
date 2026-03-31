
"""
86.py — httpserve_plus: Static HTTP server with Range, caching, gzip, and directory index
Features:
  - Serves files from a root directory (GET/HEAD)
  - Supports Range requests (partial content), If-Modified-Since, ETag
  - Optional gzip on-the-fly for text types when client accepts it
  - Directory listing with sorting and human sizes; index files preferred (index.html, index.htm)
  - Access log to stdout; --bind address and --port; --cors to enable CORS headers
Usage:
  python 86.py --root ./public --port 8080 --cors
"""
import argparse, datetime, email.utils, gzip, io, mimetypes, os, posixpath, re, socketserver, sys, time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

INDEX_CANDIDATES = ["index.html", "index.htm"]

def http_date(ts):
    return email.utils.formatdate(ts, usegmt=True)

def parse_http_date(s):
    try:
        return email.utils.parsedate_to_datetime(s)
    except Exception:
        return None

class Handler(SimpleHTTPRequestHandler):
    server_version = "httpserve_plus/1.0"

    def __init__(self, *a, directory=None, enable_cors=False, **kw):
        self.enable_cors = enable_cors
        super().__init__(*a, directory=directory, **kw)

    def log_message(self, fmt, *args):
        sys.stdout.write("%s - - [%s] %s\n" % (self.address_string(),
                                                time.strftime("%d/%b/%Y %H:%M:%S"),
                                                fmt % args))

    def end_headers(self):
        if self.enable_cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Range, If-Modified-Since, If-None-Match")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def guess_type(self, path):
        base, ext = os.path.splitext(path)
        if not mimetypes.inited: mimetypes.init()
        return mimetypes.types_map.get(ext.lower(), "application/octet-stream")

    def send_head(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            for name in INDEX_CANDIDATES:
                cand = os.path.join(path, name)
                if os.path.exists(cand):
                    path = cand; break
            else:
                return self.list_directory(path)
        ctype = self.guess_type(path)
        try:
            f = open(path, "rb")
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return None

        try:
            st = os.fstat(f.fileno())
            last_mod = http_date(st.st_mtime)
            etag = f'W/"{st.st_mtime}-{st.st_size}"'
            ims = self.headers.get("If-Modified-Since")
            inm = self.headers.get("If-None-Match")
            if (ims and parse_http_date(ims) and st.st_mtime <= parse_http_date(ims).timestamp()) or (inm and inm == etag):
                self.send_response(HTTPStatus.NOT_MODIFIED)
                self.send_header("ETag", etag)
                self.send_header("Last-Modified", last_mod)
                self.end_headers()
                f.close()
                return None

            self.send_response(HTTPStatus.OK)
            self.send_header("Content-type", ctype)
            self.send_header("Last-Modified", last_mod)
            self.send_header("ETag", etag)

            # Range support
            rng = self.headers.get("Range")
            start = 0; end = st.st_size - 1
            if rng:
                m = re.match(r"bytes=(\d*)-(\d*)", rng)
                if m:
                    if m.group(1): start = int(m.group(1))
                    if m.group(2): end = int(m.group(2))
                    end = min(end, st.st_size - 1)
                    if start > end or start >= st.st_size:
                        self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "Invalid range")
                        f.close(); return None
                    self.send_response(HTTPStatus.PARTIAL_CONTENT)
                    self.send_header("Content-Range", f"bytes {start}-{end}/{st.st_size}")
            length = end - start + 1

            # Gzip only for textual content and when not a range
            accept_gz = "gzip" in (self.headers.get("Accept-Encoding") or "")
            use_gz = (accept_gz and rng is None and ctype.startswith(("text/", "application/javascript", "application/json", "application/xml")))
            if use_gz:
                # compress in-memory chunked
                with io.BytesIO() as buf:
                    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
                        f.seek(start); remaining = length
                        while remaining > 0:
                            chunk = f.read(min(64*1024, remaining))
                            if not chunk: break
                            gz.write(chunk)
                            remaining -= len(chunk)
                    out = buf.getvalue()
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                if self.command == "GET":
                    self.wfile.write(out)
                f.close()
                return None
            else:
                self.send_header("Content-Length", str(length))
                self.end_headers()
                if self.command == "GET":
                    f.seek(start)
                    self.copyfile(f, self.wfile, length)
                f.close()
                return None
        except Exception:
            f.close()
            raise

    def copyfile(self, source, outputfile, remaining=None):
        bufsize = 64 * 1024
        if remaining is None:
            while True:
                buf = source.read(bufsize)
                if not buf: break
                outputfile.write(buf)
        else:
            left = remaining
            while left > 0:
                n = min(bufsize, left)
                buf = source.read(n)
                if not buf: break
                outputfile.write(buf)
                left -= len(buf)

    def list_directory(self, path):
        try:
            entries = os.listdir(path)
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND, "No permission to list directory")
            return None
        entries.sort()
        displaypath = html_escape(unquote(self.path))
        r = []
        r.append("<!DOCTYPE html><html><meta charset='utf-8'><title>Index of %s</title>" % displaypath)
        r.append("<style>body{font-family:system-ui,Arial} table{border-collapse:collapse} td,th{padding:4px 8px;border-bottom:1px solid #ddd} .sz{text-align:right;color:#666}</style>")
        r.append("<h3>Index of %s</h3><table>" % displaypath)
        r.append("<tr><th>Name</th><th class='sz'>Size</th><th>Last Modified</th></tr>")
        parent = os.path.dirname(self.path.rstrip("/"))
        if parent and parent != self.path:
            r.append("<tr><td><a href='%s'>..</a></td><td></td><td></td></tr>" % (parent or "/"))
        for name in entries:
            fullname = os.path.join(path, name)
            display = html_escape(name) + ("/" if os.path.isdir(fullname) else "")
            st = os.stat(fullname)
            href = name + ("/" if os.path.isdir(fullname) else "")
            r.append("<tr><td><a href='%s'>%s</a></td><td class='sz'>%s</td><td>%s</td></tr>" % (
                href, display, human(st.st_size) if os.path.isfile(fullname) else "-", time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))))
        r.append("</table></html>")
        enc = "\n".join(r).encode("utf-8", "surrogateescape")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(enc)))
        self.end_headers()
        return io.BytesIO(enc)

def human(n):
    u = ["B","KB","MB","GB","TB","PB"]
    i = 0
    while n >= 1024 and i < len(u)-1:
        n /= 1024.0; i += 1
    return ("%0.1f %s" % (n, u[i])) if i else ("%d B" % n)

def html_escape(s):
    return s.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--cors", action="store_true")
    args = ap.parse_args()
    root = os.fspath(Path(args.root).resolve())
    handler = lambda *a, **kw: Handler(*a, directory=root, enable_cors=args.cors, **kw)
    with ThreadingHTTPServer((args.bind, args.port), handler) as httpd:
        sa = httpd.socket.getsockname()
        print(f"Serving {root} on http://{sa[0]}:{sa[1]} (CORS={'on' if args.cors else 'off'})")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down.")

if __name__ == "__main__":
    main()
