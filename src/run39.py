"""Shared resources, readiness policy and strict request parser for RC8.3."""
from contextlib import closing
import json
import math
from pathlib import Path
import sqlite3
import tempfile
from threading import Lock
import time

from . import run36
from .trial34 import MIME, STATIC


def resources():
    files = {**run36.OWNER, **run36.OFFICE,
             "/mail48.js": "pals47/mail.js", "/mail48.css": "pals47/mail.css",
             "/bookmark.js": "pals47/bookmark.js", "/framing.js": "studio/framing.js",
             "/card48.js": "pals47/card.js", "/office48.js": "pals47/office.js",
             "/office48.css": "pals47/office.css",
             "/owner": run36.OWNER["/"], "/desk": run36.OFFICE["/"], "/audit": run36.OFFICE["/"],
             "/": "judge39/index.html", "/app.js": "judge39/app.js",
             "/style.css": "judge39/style.css", "/role.js": "judge39/role.js"}
    out = {}
    for route, name in files.items():
        file = STATIC / name
        if file.resolve() != file:
            raise OSError("Unexpected application asset")
        data = file.read_text(encoding="utf-8")
        if route == "/":
            from .showcase45 import add_samples
            data = add_samples(data)
        if route in {"/owner", "/desk", "/audit"}:
            marker = '<meta charset="utf-8">'
            if data.count(marker) != 1:
                raise ValueError("Check role bootstrap")
            data = data.replace(marker, marker+'<script src="/role.js"></script>')
        if route == "/desk.js":
            old = 'const key=location.hash.slice(1);\nhistory.replaceState(null,"","/");'
            if old not in data:
                raise ValueError("Review legacy desk bootstrap")
            data = data.replace(old, 'const key="";')
        out[route] = (data.encode(), MIME[file.suffix])
    return out


class Probe:
    def __init__(self, rooms, status):
        self.rooms, self.status = rooms, status
        self.lock = Lock()
        self.next, self.storage = 0, False

    def writable(self):
        # Exercise SQLite transactions without writing to any judge ledger.
        with self.lock:
            if time.monotonic() >= self.next:
                try:
                    with tempfile.TemporaryDirectory(dir=self.rooms.folder) as td:
                        with closing(sqlite3.connect(Path(td)/"check.db")) as conn, conn:
                            conn.execute("CREATE TABLE probe (n INTEGER)")
                            conn.execute("INSERT INTO probe VALUES (1)")
                except (OSError, sqlite3.Error):
                    self.storage = False
                else:
                    self.storage = True
                self.next = time.monotonic() + 3
            return self.storage and self.rooms.cleanup_ok

    def check(self, strict=False):
        dino, hsv = self.status("dinov2"), self.status("hsv")
        storage = self.writable()
        ready = storage and hsv == "ready" and dino == "ready"
        available = ready or (not strict and storage and hsv == "ready" and dino == "model_error")
        state = "ready" if ready else "degraded" if available else "unavailable"
        return dict(state=state, dinov2=dino, hsv=hsv, storage=storage), 200 if available else 503


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field")
    return obj


def finite(text):
    number = float(text)
    if not math.isfinite(number):
        raise ValueError("Non-finite number")
    return number


def decode_request(raw):
    """Large requests carry one flat, ASCII photo envelope. Bound structure before parsing."""
    large = len(raw) > 4096
    if large and (not raw.isascii() or raw.count(b",") > 8 or raw.count(b"{") != 1
                  or b"[" in raw or b"\\" in raw or b"\x00" in raw):
        raise ValueError("Expected a plain photo upload")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields,
                      parse_constant=finite, parse_float=finite)
    if not isinstance(data, dict):
        raise ValueError("Expected an object")
    if large and (data.get("type") != "receive" or not isinstance(data.get("photo"), str)
                  or len(raw) - len(data["photo"]) > 4096
                  or data.keys() - {"type", "revision", "lang", "participate", "photo"}):
        raise ValueError("Only the photo may exceed the normal request limit")
    return data
