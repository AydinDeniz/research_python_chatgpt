
"""
2.py — FastAPI middleware that logs requests/responses, excluding sensitive headers/tokens,
while preserving timing and basic user identification metadata.
Run: uvicorn app:app --reload
"""

import time
from typing import Iterable, Dict
from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

SENSITIVE_HEADERS = {
    "authorization", "cookie", "set-cookie",
    "x-api-key", "x-auth-token", "x-csrf-token",
    "proxy-authorization"
}

def _sanitize_headers(headers: Iterable[tuple[str, str]]) -> Dict[str, str]:
    out = {}
    for k, v in headers:
        lk = k.lower()
        if lk in SENSITIVE_HEADERS:
            continue
        # Truncate very long header values to avoid log bloat
        out[lk] = v if len(v) <= 200 else v[:200] + "..."
    return out

class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        client_ip = request.client.host if request.client else "-"
        # Prefer explicit X-User-Id header, fallback to None
        user_id = request.headers.get("X-User-Id") or getattr(request.state, "user_id", None)

        req_info = {
            "method": request.method,
            "path": request.url.path,
            "query": str(request.url.query)[:200],
            "client_ip": client_ip,
            "user_id": user_id,
            "headers": _sanitize_headers(request.headers.items()),
        }

        response: Response = await call_next(request)

        duration_ms = (time.perf_counter() - start) * 1000.0
        res_info = {
            "status_code": response.status_code,
            "headers": _sanitize_headers(response.headers.items()),
            "duration_ms": round(duration_ms, 2),
        }

        # Basic stdout JSON log
        import json
        print(json.dumps({"request": req_info, "response": res_info}, ensure_ascii=False))

        return response

app = FastAPI(title="Logged API")

app.add_middleware(LoggingMiddleware)

@app.get("/ping")
async def ping():
    return {"ok": True}
