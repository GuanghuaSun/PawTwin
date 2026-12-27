"""Shared static root and privacy-preserving HTTP response headers."""
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path

STATIC = Path(__file__).resolve().parent
MIME = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}


class Handler(BaseHTTPRequestHandler):
    server_version = "PawTwin"
    sys_version = ""

    def log_message(self, *_):
        pass

    def respond(self, data, code=200, mime="application/json"):
        payload = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", mime if mime == "image/jpeg" else mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; "
                         "img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; "
                         "form-action 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(payload)
