"""Verify bounded ASGI work and shutdown using only disposable synthetic calls."""
import asyncio
from contextlib import closing
from http.client import HTTPConnection
from threading import Event, Thread
import unittest
from unittest.mock import AsyncMock, Mock, patch

from src import asgi55, run39, serve55


def message(path="/room", method="POST", size=2, more=()):
    fields = [(b"host", b"127.0.0.1:8739")]
    if method == "POST":
        fields += [(b"origin", b"http://127.0.0.1:8739"), (b"content-type", b"application/json"),
                   (b"content-length", str(size).encode())]
    return dict(type="http", method=method, path=path, raw_path=path.encode(), query_string=b"",
                headers=fields + list(more))


class AsyncChecks(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.rooms = Mock()
        self.rooms.request.return_value = {"ok": True}
        self.app = asgi55.Application(self.rooms, {"127.0.0.1:8739"}, {}, Mock())
        self.addCleanup(self.app.shutdown)

    async def call(self, scope, read=None):
        send = AsyncMock()
        await self.app(scope, read or AsyncMock(return_value={"type": "http.request", "body": b"{}"}), send)
        start, end = [c.args[0] for c in send.await_args_list]
        self.assertEqual(dict(start["headers"])[b"cache-control"], b"no-store")
        self.assertEqual(int(dict(start["headers"])[b"content-length"]), len(end["body"]))
        return start["status"]

    async def test_reject_before_read(self):
        for item in (b"content-type", b"host", b"x-session", b"x-room", b"origin", b"content-length"):
            headers = [(item, b"a"), (item, b"b")]
            read = AsyncMock()
            self.assertEqual(await self.call(message(more=headers), read), 403)
            read.assert_not_called()
        self.rooms.preflight.side_effect = PermissionError
        read = AsyncMock()
        self.assertEqual(await self.call(message("/action", size=15000), read), 403)
        read.assert_not_called()
        self.rooms.request.assert_not_called()

    async def test_encoding_size_routes(self):
        self.assertEqual(await self.call(message(more=[(b"content-encoding", b"gzip")])), 400)
        self.assertEqual(await self.call(message(more=[(b"x-ignored", b"A"*16385)])), 431)
        self.assertEqual(await self.call(message(size=4097)), 413)
        self.assertEqual(await self.call(message("/action", size=asgi55.UPLOAD_LIMIT+1)), 413)
        self.assertEqual(await self.call(message(method="PUT")), 405)
        self.assertEqual(await self.call(dict(message(), raw_path=b"/%72oom")), 404)
        self.assertEqual(await self.call(dict(message(), query_string=b"anything")), 404)
        self.rooms.request.assert_not_called()

    async def test_body_disconnect_deadline_and_success(self):
        read = AsyncMock(side_effect=[{"type": "http.request", "body": b"{", "more_body": True},
                                      {"type": "http.disconnect"}])
        self.assertEqual(await self.call(message(), read), 400)
        self.assertEqual(await self.call(message(size=1)), 413)
        with patch.object(asgi55, "BODY_SECONDS", .01):
            self.assertEqual(await self.call(message(), asyncio.Event().wait), 408)
        self.rooms.request.assert_not_called()
        chunks = [{"type": "http.request", "body": b"{", "more_body": True},
                  {"type": "http.request", "body": b"}"}]
        self.assertEqual(await self.call(message(), AsyncMock(side_effect=chunks)), 200)
        self.rooms.request.assert_called_once_with("/room", {}, "", "")

    async def test_busy_response_and_liveness(self):
        with patch.object(asgi55, "QUEUE_SECONDS", .01):
            async with asgi55.slot(self.app.uploads), asgi55.slot(self.app.uploads):
                read = AsyncMock()
                self.assertEqual(await self.call(message("/action", size=5000), read), 429)
                read.assert_not_called()
                self.assertEqual(await self.call(message("/livez", "GET")), 200)
                self.assertEqual(await self.call(message()), 200)

    async def test_cancellation_retains_admission_until_worker_finishes(self):
        started, finish = Event(), Event()
        self.app.requests = asyncio.BoundedSemaphore(1)

        def slow(*_):
            started.set()
            finish.wait(3)
            return {}

        self.rooms.request.side_effect = slow
        future = asyncio.create_task(self.call(message()))
        try:
            self.assertTrue(await asyncio.to_thread(started.wait, 2))
            future.cancel()
            await asyncio.sleep(.025)
            self.assertTrue(self.app.requests.locked())
            self.assertEqual(await self.call(message("/livez", "GET")), 200)
        finally:
            finish.set()
        with self.assertRaises(asyncio.CancelledError):
            await future
        self.assertFalse(self.app.requests.locked())

    async def test_monitor_failure_is_not_ready(self):
        self.app.sweeping = False
        self.assertEqual(await self.call(message("/readyz", "GET")), 503)
        self.assertEqual(await self.call(message("/livez", "GET")), 200)


class ProcessChecks(unittest.TestCase):
    def test_invalid_data(self):
        for bad in (b'{"n":1,"n":2}', b'{"x":{"n":2,"n":1}}', b'{"n":1e400}', b'{"n":NaN}',
                    b'{"n":Infinity}', b'\xff\xfe{\x00}\x00'):
            with self.assertRaises(ValueError):
                run39.decode_request(bad)

    def test_loopback_only(self):
        with self.assertRaises(ValueError):
            serve55.Server("0.0.0.0", 0, 0, Mock(), Mock())

    def test_shutdown_drains_existing_request(self):
        entered, release = Event(), Event()

        def blocking(*args):
            entered.set()
            release.wait(4)
            return {"finished": True}

        rooms = Mock()
        rooms.request.side_effect = blocking
        with patch.object(run39, "resources", return_value={}):
            server = self.enterContext(serve55.Server("127.0.0.1", 0, 0, rooms, Mock()))
        host = "127.0.0.1:" + str(server.server_port)
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            with closing(HTTPConnection(host, timeout=5)) as conn:
                conn.request("POST", "/room", b"{}", {"Content-Type": "application/json", "Origin": "http://"+host})
                self.assertTrue(entered.wait(3))
                server.shutdown()
                thread.join(.2)
                self.assertTrue(thread.is_alive())
                release.set()
                result = conn.getresponse()
                self.assertEqual(result.status, 200)
                self.assertEqual(result.read(), b'{"finished":true}')
        finally:
            release.set()
            server.shutdown()
            thread.join(4)
        self.assertFalse(thread.is_alive())
