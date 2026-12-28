"""HTTP policy and bounded dispatch for the single-model ASGI service."""
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
import json
import re

from . import link36, monitor59, rooms39, run39
from .trial34 import HEADERS

CONTROL_LIMIT = 4096
UPLOAD_LIMIT = 20 * 1024**2 + CONTROL_LIMIT
ROUTES = frozenset({"/room", "/alive"}.union(*rooms39.SCOPES.values()))
PHOTO = re.compile(r"/photo/((?:cat|dog)[0-9]{2})\.jpg")
BODY_SECONDS = 15
QUEUE_SECONDS = 4


class Reject(Exception):
    def __init__(self, status):
        self.status = status


def reply(data, status=200, mime="application/json"):
    if not isinstance(data, bytes):
        data = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    if mime != "image/jpeg":
        mime += "; charset=utf-8"
    headers = [*HEADERS, (b"content-type", mime.encode()), (b"content-length", str(len(data)).encode())]
    if status in (429, 503):
        headers.append((b"retry-after", b"2"))
    return status, headers, data


def validate(scope, hosts):
    method, path = scope["method"], scope["path"]
    if method not in ("GET", "POST"):
        raise Reject(405)
    if scope["query_string"] or scope.get("raw_path") != path.encode("utf8"):
        raise Reject(404)
    if len(scope["headers"]) > 64 or sum(len(k) + len(v) for k, v in scope["headers"]) > 16384:
        raise Reject(431)
    fields = {}
    for key, value in scope["headers"]:
        name = key.lower()
        if name in (b"transfer-encoding", b"content-encoding", b"upgrade", b"expect"):
            raise Reject(400)
        if name in (b"host", b"origin", b"content-type", b"content-length", b"x-room", b"x-session"):
            if name in fields or not value.isascii():
                raise Reject(403)
            fields[name] = value.decode("ascii")
    host = fields.get(b"host")
    if host not in hosts:
        raise Reject(403)
    if method == "GET":
        if fields.get(b"content-length", "0") != "0":
            raise Reject(400)
        return None
    if path not in ROUTES:
        raise Reject(404)
    if fields.get(b"origin") != "http://" + host or fields.get(b"content-type") != "application/json":
        raise Reject(403)
    token, session = fields.get(b"x-room", ""), fields.get(b"x-session", "")
    if path == "/room" and (token or session):
        raise Reject(403)
    return token, session, fields.get(b"content-length", "")


@asynccontextmanager
async def slot(pool):
    try:
        async with asyncio.timeout(QUEUE_SECONDS):
            await pool.acquire()
    except TimeoutError as exc:
        raise Reject(429) from exc
    try:
        yield
    finally:
        pool.release()


async def read_body(receive, size):
    data = bytearray()
    # A continuous photo upload on a slow connection can exceed the idle deadline.
    total = 60 if size > CONTROL_LIMIT else BODY_SECONDS
    async with asyncio.timeout(total):
        while True:
            async with asyncio.timeout(BODY_SECONDS):
                event = await receive()
            if event["type"] != "http.request":
                raise Reject(400)
            block = event.get("body", b"")
            if len(data) + len(block) > size:
                raise Reject(413)
            data.extend(block)
            if not event.get("more_body", False):
                if len(data) != size:
                    raise Reject(400)
                return data


class Application:
    def __init__(self, rooms, hosts, files, probe):
        self.rooms, self.hosts, self.files, self.probe = rooms, hosts, files, probe
        self.uploads = asyncio.BoundedSemaphore(2)
        self.requests = asyncio.BoundedSemaphore(10)
        self.work = ThreadPoolExecutor(max_workers=10, thread_name_prefix="business")
        self.monitor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="health")
        self.auth = ThreadPoolExecutor(max_workers=2, thread_name_prefix="preflight")
        self.counts = Counter()
        self.observer = (monitor59.Observer(rooms, probe)
                         if isinstance(rooms, rooms39.Rooms) and rooms.prints is not None else None)
        self.sweeping = True

    def shutdown(self):
        # Finish admitted writes before releasing the process-wide ledger adapter.
        self.work.shutdown(wait=True, cancel_futures=True)
        self.auth.shutdown(wait=True, cancel_futures=True)
        self.monitor.shutdown(wait=True, cancel_futures=True)
        if self.observer:
            self.observer.publish(self.sweeping, stopped=True)

    async def heartbeat(self):
        while True:
            await self.offload(self.monitor, self.observer.publish, self.sweeping)
            await asyncio.sleep(monitor59.INTERVAL)

    async def sweep(self):
        async with asyncio.TaskGroup() as tasks:
            if self.observer:
                tasks.create_task(self.heartbeat())
            await self.cleanup()

    async def cleanup(self):
        while True:
            await asyncio.sleep(1)
            try:
                await self.offload(self.monitor, self.rooms.sweep)
                self.sweeping = True
            except Exception:
                self.counts["sweep_failures"] += 1
                self.sweeping = False

    @staticmethod
    async def offload(pool, fn, *args):
        job = asyncio.get_running_loop().run_in_executor(pool, fn, *args)
        try:
            return await asyncio.shield(job)
        except asyncio.CancelledError:
            # Cancelling the coroutine cannot interrupt a running SQLite write.
            # Keep its upload and worker slots until the thread really finishes.
            await asyncio.gather(job, return_exceptions=True)
            raise

    def photo(self, path):
        from .pals47 import NAMES, photo
        match = PHOTO.fullmatch(path)
        if not match or match[1] not in NAMES:
            raise Reject(404)
        try:
            return reply(photo(match[1]), mime="image/jpeg")
        except (OSError, ValueError, KeyError) as exc:
            raise Reject(503) from exc

    def action(self, path, raw, token, session):
        try:
            data = run39.decode_request(raw)
            value = self.rooms.request(path, data, token, session)
        except rooms39.Capacity:
            return reply({"error": "capacity"}, 429)
        except link36.LinkError as error:
            return reply({"error": str(error)}, 409)
        except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
            return reply({}, 409)
        if self.observer and path in ("/view", "/action") and isinstance(value, dict):
            view = value.get("view")
            if isinstance(view, dict) and view.get("error"):
                self.observer.traffic.print_error(view["error"])
        return reply(value)

    async def post(self, path, receive, token, session, length):
        if path != "/room":
            await self.offload(self.auth, self.rooms.preflight, path, token)
        limit = UPLOAD_LIMIT if path == "/action" else CONTROL_LIMIT
        if not re.fullmatch("[0-9]{1,9}", length) or not 0 < int(length) <= limit:
            raise Reject(413)
        size = int(length)

        async def process():
            raw = await read_body(receive, size)
            async with slot(self.requests):
                return await self.offload(self.work, self.action, path, raw, token, session)

        if size > CONTROL_LIMIT:
            async with slot(self.uploads):
                return await process()
        return await process()

    async def dispatch(self, scope, receive):
        values = validate(scope, self.hosts)
        path = scope["path"]
        if values is not None:
            return await self.post(path, receive, *values)
        if path == "/livez":
            return reply({"running": True})
        if path in ("/healthz", "/readyz"):
            if not self.sweeping:
                return reply({"state": "unavailable"}, 503)
            return reply(*await self.offload(self.monitor, self.probe.check, path == "/readyz"))
        if path.startswith("/photo/"):
            async with slot(self.requests):
                return await self.offload(self.work, self.photo, path)
        if path not in self.files:
            raise Reject(404)
        data, mime = self.files[path]
        return reply(data, mime=mime)

    async def __call__(self, scope, receive, send):
        if not self.observer:
            await self.respond(scope, receive, send)
            return
        status = None
        started = self.observer.traffic.start()
        try:
            status = await self.respond(scope, receive, send)
        finally:
            self.observer.traffic.finish(started, status)

    async def respond(self, scope, receive, send):
        try:
            status, headers, body = await self.dispatch(scope, receive)
        except Reject as error:
            status, headers, body = reply({}, error.status)
        except PermissionError:
            status, headers, body = reply({}, 403)
        except TimeoutError:
            status, headers, body = reply({}, 408)
        except Exception:
            status, headers, body = reply({}, 503)
        self.counts[str(status)] += 1
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
        return status
