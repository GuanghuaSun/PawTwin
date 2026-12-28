"""Offline checks for bounded, request-blind monitoring. No gallery or actual key required."""
import asyncio
from contextlib import closing, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

from src import asgi55, monitor59 as m, rooms39


class Queue:
    def __init__(self, root):
        self.path = root / "synthetic.sqlite3"
        with self.access() as db, db:
            db.execute("CREATE TABLE jobs(state TEXT, created REAL, marker TEXT)")

    def access(self):
        return closing(sqlite3.connect(self.path))

    def clock(self):
        return 100

    def sweep(self):
        pass


@unittest.skipUnless(os.name == "posix", "Matches the Linux service profile")
class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / m.FILE
        self.rooms = rooms39.Rooms(self.root)
        self.rooms.prints = Queue(self.root)
        self.probe = Mock()
        self.probe.check.return_value = ({"state": "ready"}, 200)
        self.app = asgi55.Application(self.rooms, {"localhost"}, {}, self.probe)
        self.addCleanup(self.app.shutdown)
        self.obs = self.app.observer
        self.disk = self.enterContext(patch.object(m.shutil, "disk_usage",
                                                return_value=SimpleNamespace(free=2**30)))

    def test_status_counter_window_and_fixed_buckets(self):
        t = self.obs.traffic
        with patch.object(m.time, "monotonic", return_value=100) as clock:
            a, b = t.start(), t.start()
            self.assertEqual(t.read()["in_flight"], 2)
            t.finish(a, 403)
            t.finish(b, None)
            for status in [429]*5 + [503]*3:
                t.finish(t.start()-6, status)
            h = t.read()
            self.assertEqual((h["completed"], h["interrupted"], h["peak"]), (9, 1, 2))
            self.assertEqual((h["rejected_4xx"], h["forbidden_403"], h["errors_5xx"]), (6, 1, 3))
            self.assertEqual(h["latency_ms"]["bins"], [1,0,0,0,0,0,0,8,0])
            self.assertEqual(self.obs.collect(True)["alerts"], ["server_error","slow_requests","throttled"])
            clock.return_value = 161
            self.assertEqual(self.obs.collect(True)["alerts"], [])
            self.assertEqual(t.read()["errors_5xx"], 3)

    def test_ages_capacity_and_metadata_only(self):
        rows = [("queued", 78, "PRIVATE-QUEUE")]*5 + [("running", 85, "PRIVATE-TASK")]
        rows += [("ready", 1, "PRIVATE-CAPTION")]*10
        with self.rooms.prints.access() as db, db:
            db.executemany("INSERT INTO jobs VALUES(?,?,?)", rows)
        self.assertTrue(self.obs.publish(True))
        q = json.loads(self.path.read_bytes())["queue"]
        self.assertEqual(q, dict(queued=5, running=1, ready=10, slots=6, capacity=16,
                                oldest_active_s=22, oldest_ready_s=99))
        self.assertNotIn("PRIVATE-", self.path.read_text())
        self.assertEqual(m.check(self.root), (1, ["inbox_full","queue_old","queue_saturated"]))

    def test_no_path_or_detail_from_failures(self):
        self.disk.return_value.free = 10
        self.probe.check.return_value = ({"state":"PRIVATE-MODEL"}, 200)
        with patch.object(self.rooms.prints, "access", side_effect=OSError("PRIVATE-DB")):
            self.assertTrue(self.obs.publish(False))
        self.assertNotIn("PRIVATE-", self.path.read_text())
        self.assertEqual(m.check(self.root), (1, ["cleanup_failed","disk_low","probe_unavailable","queue_unavailable"]))
        self.probe.check.return_value = ({"state": "degraded"}, 200)
        self.disk.side_effect = OSError("PRIVATE-PATH")
        self.assertEqual(self.obs.collect(True)["alerts"], ["disk_unknown","model_degraded"])

    def test_failed_replace_preserves_previous_and_recovers(self):
        self.assertTrue(self.obs.publish(True))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        before = self.path.read_bytes()
        err = StringIO()
        with patch.object(m.os, "replace", side_effect=OSError("PRIVATE-PATH")), redirect_stderr(err):
            self.assertFalse(self.obs.publish(True))
            self.assertFalse(self.obs.publish(True))
        self.assertEqual(err.getvalue(), "Station monitor snapshot unavailable\n")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(list(self.root.glob(".pulse-*")))
        self.assertTrue(self.obs.publish(True))
        self.assertEqual(json.loads(self.path.read_bytes())["write_failures"], 2)
        self.assertEqual(m.check(self.root), (0, []))

    def test_symlinks_and_loose_permissions(self):
        target = self.root / "elsewhere"
        target.write_bytes(b"PRIVATE")
        self.path.symlink_to(target)
        with redirect_stderr(StringIO()):
            self.assertFalse(self.obs.publish(True))
        self.assertEqual(target.read_bytes(), b"PRIVATE")
        self.assertEqual(m.check(self.root), (2, ["monitor_unavailable"]))
        self.path.unlink()
        self.assertTrue(self.obs.publish(True))
        self.path.chmod(0o644)
        self.assertEqual(m.check(self.root)[0], 2)
        self.path.chmod(0o600)

    def test_stale_missing_invalid_and_unknown_alert(self):
        self.assertEqual(m.check(self.root)[0], 2)
        self.assertTrue(self.obs.publish(True))
        raw = json.loads(self.path.read_bytes())
        with patch.object(m.time, "time", return_value=raw["heartbeat"] + 16):
            self.assertEqual(m.check(self.root), (2, ["stale_heartbeat"]))
        raw["alerts"] = ["PRIVATE-FORGED"]
        self.path.write_text(json.dumps(raw))
        self.assertEqual(m.check(self.root), (2, ["monitor_unavailable"]))
        self.path.write_bytes(b"{bad")
        self.assertEqual(m.check(self.root), (2, ["monitor_unavailable"]))

    async def test_no_http_surface_or_request_material(self):
        marker = "PRIVATE-USER"
        host = [(b"host", b"localhost")]
        for path in ["/metrics", "/monitor59.json", "/" + marker]:
            scope = dict(method="GET", path=path, raw_path=path.encode(), query_string=b"", headers=host)
            send = AsyncMock()
            await self.app(scope, AsyncMock(), send)
            self.assertEqual(send.await_args_list[0].args[0]["status"], 404)
        body = json.dumps(dict(caption=marker)).encode()
        headers = host + [(b"origin", b"http://localhost"), (b"content-type", b"application/json"),
                           (b"x-session", marker.encode()), (b"x-room", marker.encode()),
                           (b"content-length", str(len(body)).encode())]
        scope = dict(method="POST", path="/view", raw_path=b"/view", query_string=b"", headers=headers)
        read = AsyncMock(return_value=dict(type="http.request",body=body))
        with patch.object(self.rooms, "preflight"), patch.object(self.rooms, "request") as req:
            req.return_value = dict(view=dict(error="print_storage", caption=marker))
            await self.app(scope, read, AsyncMock())
            req.return_value = dict(view=dict(error=marker))
            await self.app(scope, read, AsyncMock())
            req.side_effect = RuntimeError(marker)
            await self.app(scope, read, AsyncMock())
        self.assertTrue(self.obs.publish(True))
        raw = self.path.read_text()
        for word in (marker,"/metrics","/monitor59.json","/view","localhost","caption","session"):
            self.assertNotIn(word,raw)
        d = json.loads(raw)
        self.assertEqual(d["alerts"], ["print_error","server_error"])
        self.assertEqual(d["http"]["completed"], 6)
        self.assertEqual(d["http"]["print_error_views"]["print_storage"], 1)

    async def test_send_cancellation_releases_metrics(self):
        scope = dict(method="GET", path="/livez", raw_path=b"/livez", query_string=b"",
                     headers=[(b"host", b"localhost")])
        with self.assertRaises(asyncio.CancelledError):
            await self.app(scope, AsyncMock(), AsyncMock(side_effect=asyncio.CancelledError))
        result = self.obs.traffic.read()
        self.assertEqual((result["interrupted"], result["in_flight"],result["completed"]), (1,0,0))

    async def test_periodic_heartbeat_and_shutdown(self):
        with patch.object(m, "INTERVAL", .02):
            task = asyncio.create_task(self.app.sweep())
            try:
                async with asyncio.timeout(3):
                    while not self.path.exists():
                        await asyncio.sleep(.01)
                    self.assertEqual(m.check(self.root), (0, []))
                    self.probe.check.return_value = (dict(state="degraded"), 200)
                    while m.check(self.root)[0] != 1:
                        await asyncio.sleep(.01)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        self.app.shutdown()
        self.assertEqual(m.check(self.root), (1, ["model_degraded","stopped"]))
