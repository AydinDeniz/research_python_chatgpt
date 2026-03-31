
"""
3.py — Flask file uploader with temporary, one-time download URLs.
- Each uploaded file receives a token.
- The token expires after 10 minutes OR after one successful download (whichever comes first).
Run: flask --app app run
"""

import os
import time
import mimetypes
import secrets
from pathlib import Path
from typing import Dict, Tuple

from flask import Flask, request, send_file, jsonify, abort, url_for

UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", "/tmp/uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# token -> (filepath, expires_at_epoch, remaining_downloads)
TOKENS: Dict[str, Tuple[Path, float, int]] = {}

EXPIRY_SECONDS = 600  # 10 minutes
MAX_DOWNLOADS = 1

app = Flask(__name__)

def _cleanup_tokens():
    now = time.time()
    expired = [t for t, (_, exp, rem) in TOKENS.items() if exp <= now or rem <= 0]
    for t in expired:
        path, _, _ = TOKENS.pop(t, (None, None, None))
        if path and path.exists():
            try:
                path.unlink()
            except Exception:
                pass  # best effort cleanup

@app.post("/upload")
def upload():
    _cleanup_tokens()
    if "file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    f = request.files["file"]
    if f.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    # Avoid directory traversal, keep basename only
    filename = os.path.basename(f.filename)
    # Give a unique on-disk name to avoid collisions
    unique_name = f"{secrets.token_hex(8)}_{filename}"
    dest = UPLOAD_DIR / unique_name
    f.save(dest)

    token = secrets.token_urlsafe(24)
    TOKENS[token] = (dest, time.time() + EXPIRY_SECONDS, MAX_DOWNLOADS)

    return jsonify({
        "filename": filename,
        "size": dest.stat().st_size,
        "download_url": url_for("download", token=token, _external=True),
        "expires_in_seconds": EXPIRY_SECONDS,
        "remaining_downloads": MAX_DOWNLOADS
    }), 201

@app.get("/t/<token>")
def download(token: str):
    _cleanup_tokens()
    entry = TOKENS.get(token)
    if not entry:
        abort(404)
    path, expires_at, remaining = entry
    if time.time() > expires_at or remaining <= 0:
        # Expired; cleanup and 404
        TOKENS.pop(token, None)
        if path.exists():
            try:
                path.unlink()
            except Exception:
                pass
        abort(404)

    # Decrement and possibly remove after serving
    TOKENS[token] = (path, expires_at, remaining - 1)

    mimetype, _ = mimetypes.guess_type(path.name)
    resp = send_file(path, mimetype=mimetype or "application/octet-stream", as_attachment=True, download_name=os.path.basename(path))
    # If this was the last allowed download, schedule removal
    if TOKENS[token][2] <= 0:
        # Remove after request finishes
        try:
            path.unlink(missing_ok=True)  # Python 3.8+: missing_ok not available; safe guard
        except TypeError:
            try:
                if path.exists():
                    path.unlink()
            except Exception:
                pass
        TOKENS.pop(token, None)
    return resp

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
