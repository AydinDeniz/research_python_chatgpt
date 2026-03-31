
"""
47.py — Mini REST Mock Server (http.server) with JSON storage
Features:
  - Endpoints: GET/POST/PUT/DELETE /items and /items/{id}
  - Data persisted to a JSON file; auto-creates if missing
  - Simple query filtering: /items?key=value&limit=10
  - CORS headers for easy development; graceful shutdown via Ctrl+C
Usage:
  python 47.py --port 8080 --db mock.json
  curl -X POST http://localhost:8080/items -d '{"name":"foo"}'
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import argparse, json, urllib.parse, threading, os
from pathlib import Path

class DB:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        if not path.exists():
            path.write_text(json.dumps({"seq":0, "items":{}}, indent=2), encoding="utf-8")
    def load(self):
        with self.lock:
            return json.loads(self.path.read_text(encoding="utf-8"))
    def save(self, doc):
        with self.lock:
            self.path.write_text(json.dumps(doc, indent=2), encoding="utf-8")

class Handler(BaseHTTPRequestHandler):
    db: DB = None  # injected
    def _send(self, code=200, data=None, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        if data is not None:
            if isinstance(data, (dict, list)):
                data = json.dumps(data).encode("utf-8")
            elif isinstance(data, str):
                data = data.encode("utf-8")
            self.wfile.write(data)
    def do_OPTIONS(self):
        self._send(200, "")
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/items":
            qs = urllib.parse.parse_qs(parsed.query)
            doc = self.db.load()
            items = list(doc["items"].values())
            # filter
            for k, vals in qs.items():
                if k == "limit": continue
                v = vals[0]
                items = [it for it in items if str(it.get(k)) == v]
            limit = int(qs.get("limit", [len(items)])[0])
            self._send(200, items[:limit])
            return
        if parsed.path.startswith("/items/"):
            _id = parsed.path.split("/")[-1]
            doc = self.db.load()
            it = doc["items"].get(_id)
            if not it: self._send(404, {"error":"not found"}); return
            self._send(200, it); return
        self._send(404, {"error":"unknown route"})
    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length) if length else b"{}"
        try:
            return json.loads(data.decode("utf-8"))
        except Exception:
            return None
    def do_POST(self):
        if self.path == "/items":
            body = self._read_json()
            if body is None: self._send(400, {"error":"invalid json"}); return
            doc = self.db.load()
            doc["seq"] += 1; _id = str(doc["seq"])
            body["id"] = _id
            doc["items"][_id] = body
            self.db.save(doc)
            self._send(201, body); return
        self._send(404, {"error":"unknown route"})
    def do_PUT(self):
        if self.path.startswith("/items/"):
            _id = self.path.split("/")[-1]
            body = self._read_json()
            if body is None: self._send(400, {"error":"invalid json"}); return
            doc = self.db.load()
            if _id not in doc["items"]:
                self._send(404, {"error":"not found"}); return
            body["id"] = _id
            doc["items"][_id] = body
            self.db.save(doc)
            self._send(200, body); return
        self._send(404, {"error":"unknown route"})
    def do_DELETE(self):
        if self.path.startswith("/items/"):
            _id = self.path.split("/")[-1]
            doc = self.db.load()
            if _id in doc["items"]:
                del doc["items"][_id]
                self.db.save(doc)
                self._send(204, ""); return
            self._send(404, {"error":"not found"}); return
        self._send(404, {"error":"unknown route"})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--db", default="mock.json")
    args = ap.parse_args()
    db = DB(Path(args.db))
    Handler.db = db
    httpd = HTTPServer(("0.0.0.0", args.port), Handler)
    print(f"Mock server on http://0.0.0.0:{args.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down...")
        httpd.server_close()

if __name__ == "__main__":
    main()
