"""Local-only judge rehearsal with a shared model and per-room simulation ledgers."""
from contextlib import closing, nullcontext
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from threading import BoundedSemaphore, Lock
import time

from . import link36, rooms39, run36
from .trial34 import Handler as BaseHandler, MIME, STATIC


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


def decode_request(raw):
    """Large requests carry one flat, ASCII photo envelope. Bound structure before parsing."""
    large = len(raw) > 4096
    if large and (not raw.isascii() or raw.count(b",") > 8 or raw.count(b"{") != 1
                  or b"[" in raw or b"\\" in raw or b"\x00" in raw):
        raise ValueError("Expected a plain photo upload")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Expected an object")
    if large and (data.get("type") != "receive" or not isinstance(data.get("photo"), str)
                  or len(raw) - len(data["photo"]) > 4096
                  or data.keys() - {"type", "revision", "lang", "participate", "photo"}):
        raise ValueError("Only the photo may exceed the normal request limit")
    return data


class Handler(BaseHandler):
    timeout = 15

    def correct_host(self):
        return self.headers.get_all("Host") == [self.headers.get("Host")] and (
            self.headers.get("Host") in self.server.hosts)

    def do_GET(self):
        if not self.correct_host():
            return self.respond({}, 403)
        if self.path in ("/healthz", "/readyz"):
            return self.respond(*self.server.probe.check(strict=self.path == "/readyz"))
        if self.path == "/livez":
            return self.respond(dict(running=True))
        if self.path.startswith("/photo/"):
            from .pals47 import NAMES, photo
            match = re.fullmatch(r"/photo/((?:cat|dog)[0-9]{2})\.jpg", self.path)
            if not match or match[1] not in NAMES:
                return self.respond({}, 404)
            try:
                image = photo(match[1])
            except (OSError, ValueError, KeyError):
                return self.respond({}, 503)
            return self.respond(image, mime="image/jpeg")
        if self.path not in self.server.files:
            return self.respond({}, 404)
        data, mime = self.server.files[self.path]
        self.respond(data, mime=mime)

    def do_POST(self):
        if (not self.correct_host() or
                self.headers.get_all("Origin") != ["http://" + self.headers["Host"]] or
                self.headers.get_all("Content-Type") != ["application/json"] or
                self.headers.get_all("Transfer-Encoding") or
                any(len(self.headers.get_all(k, [])) > 1 for k in ("X-Room", "X-Session"))):
            return self.respond({}, 403)
        try:
            token = self.headers.get("X-Room", "")
            session = self.headers.get("X-Session", "")
            if self.path != "/room":
                self.server.rooms.preflight(self.path, token)
            length, = self.headers.get_all("Content-Length", [])
            limit = 20*1024*1024 + 4096 if self.path == "/action" else 4096
            if not re.fullmatch(r"[0-9]{1,9}", length) or not 0 < int(length) <= limit:
                return self.respond({}, 413)
            size = int(length)
            with self.server.uploads if size > 65536 else nullcontext():
                raw = self.rfile.read(size)
                if len(raw) != size:
                    return self.respond({}, 400)
                body = decode_request(raw)
                del raw
                result = self.server.rooms.request(self.path, body, token, session)
        except rooms39.Capacity:
            return self.respond(dict(error="capacity"), 429)
        except PermissionError:
            return self.respond({}, 403)
        except link36.LinkError as error:
            return self.respond(dict(error=str(error)), 409)
        except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
            return self.respond({}, 409)
        except Exception:
            return self.respond({}, 503)
        self.respond(result)


class Server(ThreadingHTTPServer):
    request_queue_size = 32

    def __init__(self, host, port, public, rooms, status):
        self.files = resources()
        self.rooms = rooms
        self.probe = Probe(rooms, status)
        self.workers = BoundedSemaphore(20)
        self.uploads = BoundedSemaphore(2)
        self.next = 0
        super().__init__((host, port), Handler)
        self.hosts = {f"{host}:{p}" for p in (self.server_port, public) if p
                      for host in ("localhost", "127.0.0.1")}

    def process_request(self, request, address):
        if not self.workers.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.workers.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.workers.release()

    def handle_error(self, request, address):
        # Never print request bodies, capability headers or browser addresses.
        print("Request interrupted", flush=True)

    def service_actions(self):
        if time.monotonic() >= self.next:
            self.rooms.sweep()
            self.next = time.monotonic() + 1


def main():
    import fcntl
    os.umask(0o077)
    for key, value in dict(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="2",
                           PAWTWIN_DINO_BACKEND="torch", TOKENIZERS_PARALLELISM="false").items():
        os.environ.setdefault(key, value)
    from . import competition_search as search, competition_vectors as vectors
    host = os.environ.get("PAWTWIN_BIND", "127.0.0.1")
    if host != "127.0.0.1" and not (host == "0.0.0.0" and Path("/.dockerenv").is_file()):
        raise ValueError("Only loopback or the dedicated Docker environment is allowed")
    port = int(os.environ.get("PAWTWIN_PORT", 8739))
    public = int(os.environ.get("PAWTWIN_PUBLIC_PORT", 8739))
    state = Path(os.environ.get("PAWTWIN_STATE", STATIC.parent/"private/stage39")).absolute()
    if state.resolve() != state:
        raise ValueError("Expected a dedicated local state directory")
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (state / ".lock").open("a") as lock, rooms39.routing():
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rooms = rooms39.Rooms(state, ttl=int(os.environ.get("PAWTWIN_TTL", "1800")))
        vectors.DEFAULT_CACHE = state / "vectors" / "dinov2-commons27.bin"
        with Server(host, port, public, rooms, search.status) as server:
            print("PawTwin local judge station starting", flush=True)
            # Avoid competing cold builds on a two-CPU host.
            search.warmup("hsv")
            search.warmup("dinov2")
            print("Station", server.probe.check()[0]["state"], flush=True)
            try:
                server.serve_forever(poll_interval=0.25)
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
