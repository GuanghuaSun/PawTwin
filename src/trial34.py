"""Static files and the same response policy for successes and application errors."""
from pathlib import Path

STATIC = Path(__file__).resolve().parent
MIME = {".js": "text/javascript", ".css": "text/css", ".html": "text/html"}
HEADERS = (
    (b"cache-control", b"no-store"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-content-type-options", b"nosniff"),
    (b"content-security-policy",
     b"default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; "
     b"img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; "
     b"form-action 'none'; base-uri 'none'"),
)
