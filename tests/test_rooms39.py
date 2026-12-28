"""Exercise isolated sessions using only disposable SQLite files."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest
from unittest.mock import patch

from src import rooms39 as r, support


class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.now = 1800000000
        self.enterContext(r.routing(test_only=True))
        self.rooms = self.start()

    def start(self):
        return r.Rooms(self.state, ttl=30, clock=lambda: self.now)

    def test_no_default_ledger(self):
        with self.assertRaises(LookupError):
            support.DB.stat()

    def test_simultaneous_transactions_are_separate(self):
        rooms = [self.rooms.create() for _ in range(5)]
        barrier = Barrier(5)

        def write(i):
            grant = rooms[i]
            room = self.rooms.lookup(r.fingerprint(grant["owner"]))
            with r.selected(room.path):
                barrier.wait(timeout=10)
                who = "a" * 32
                support.create_order(support.DB, "same-reference", 20, session=who)
                support.finish_order(support.DB, "same-reference", "confirmed", session=who)
                self.assertGreater(support.cooldown_remaining(support.DB, who), 0)
                self.assertEqual(support.DB.resolve(), room.path)
            return self.rooms.request("/desk", {}, grant["desk"])["gross"]

        with ThreadPoolExecutor(5) as pool:
            self.assertEqual(list(pool.map(write, range(5))), [2000]*5)
        self.assertEqual(self.rooms.request("/desk", {}, self.rooms.create()["audit"])["n"], 0)

    def test_never_serialize_raw_keys(self):
        grant = self.rooms.create()
        for path in self.rooms.folder.iterdir():
            for role in r.SCOPES:
                self.assertNotIn(grant[role].encode(), path.name.encode()+path.read_bytes())

    def test_separate_role_boundaries(self):
        grant = self.rooms.create()
        for key, paths in r.SCOPES.items():
            for path in set.union(*r.SCOPES.values()) - paths:
                with self.subTest(key=key, path=path), self.assertRaises(PermissionError):
                    self.rooms.request(path, {}, grant[key])
        for bad in ("", "X"*43, "short", None):
            with self.assertRaises(PermissionError):
                self.rooms.request("/desk", {}, bad)

    def test_review_and_restore(self):
        grant = self.rooms.create()
        room = self.rooms.lookup(r.fingerprint(grant["owner"]))
        with r.selected(room.path):
            who = "d"*32
            support.create_order(support.DB, "sim", 20, session=who)
            support.finish_order(support.DB, "sim", "confirmed", session=who)
        view = self.rooms.request("/desk", {}, grant["desk"])
        data = dict(month=view["month"],version=view["version"])
        values = dict(ref="REF-1", service_ref="LOG-1", checked=True, net=1840, paid=1200,
                      balance=640, days=15, short=1, goal=20)
        saved = self.rooms.request("/save", dict(**data, values=values), grant["desk"])
        data.update(version=saved["version"])
        with self.assertRaises(PermissionError):
            self.rooms.request("/approve", data, grant["desk"])
        approved = self.rooms.request("/approve", data, grant["audit"])
        self.assertEqual(approved["report"]["actual"], 0)
        with self.assertRaises(ValueError):
            self.rooms.request("/approve", data, grant["audit"])
        self.now += 5
        restarted = self.start()
        for k in ("owner", "desk", "audit"):
            with self.assertRaises(PermissionError):
                restarted.request("/alive", {}, grant[k])
        new = restarted.request("/renew", {}, grant["manage"])
        self.assertEqual(new["ttl"], 25)
        self.assertEqual(restarted.request("/desk", {}, new["audit"]), approved)

    def test_expiry_sweep_on_restart_and_idle(self):
        other = self.rooms.folder / "unrelated.txt"
        other.touch()
        grant = self.rooms.create()
        self.now += 30
        with self.assertRaises(PermissionError):
            self.rooms.request("/renew", {}, grant["manage"])
        reboot = self.start()
        self.assertFalse(reboot.live)
        reboot.create()
        self.now += 30
        reboot.sweep()
        self.assertEqual(list(reboot.folder.iterdir()), [other])

    def test_close_and_reissue(self):
        grant = self.rooms.create()
        new = self.rooms.request("/renew", {}, grant["manage"])
        for role in ("owner", "desk", "audit"):
            with self.assertRaises(PermissionError):
                self.rooms.request("/alive", {}, grant[role])
        self.rooms.request("/close", {}, new["manage"])
        self.assertFalse(list(self.rooms.folder.iterdir()))
        with self.assertRaises(PermissionError):
            self.rooms.request("/alive", {}, new["owner"])

    def test_expiry_does_not_delete_busy_database(self):
        grant = self.rooms.create()
        room = self.rooms.lookup(r.fingerprint(grant["owner"]))
        with room.lock:
            self.now += 31
            self.rooms.sweep()
            self.assertTrue(room.path.is_file())
        self.rooms.sweep()
        self.assertFalse(room.path.exists())

    def test_session_from_another_room_cannot_read_report(self):
        with patch("src.studio_ui.payload", return_value={}):
            a, b = self.rooms.create(), self.rooms.create()
            session = self.rooms.request("/begin", {}, a["owner"])["token"]
            with self.assertRaises(PermissionError):
                self.rooms.request("/report", {}, b["owner"], session)
            self.assertEqual(self.rooms.request("/report", {}, a["owner"], session)["pending"], 0)
            self.rooms.request("/begin", {}, a["owner"])
            with self.assertRaises(r.Capacity):
                self.rooms.request("/begin", {}, a["owner"])
            self.rooms.request("/stop", {}, a["owner"], session)
            with self.assertRaises(PermissionError):
                self.rooms.request("/view", {}, a["owner"], session)

    def test_capacity(self):
        for _ in range(8):
            self.rooms.create()
        with self.assertRaises(r.Capacity):
            self.rooms.create()
        self.now += 31
        self.rooms.create()
        self.assertEqual(len(self.rooms.live), 1)
