"""Exercise RC8 room and ledger invariants exclusively on temporary synthetic data."""
from concurrent.futures import ThreadPoolExecutor
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from src import mail47, receipt36, rooms39, run39, support


class ProtectionTests(TestCase):
    def setUp(self):
        self.state = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(rooms39.routing(test_only=True))
        self.now, self.ticks = 1800000000, 50
        self.rooms = self.restart()
        self.keys = self.rooms.create()
        self.room = self.rooms.lookup(rooms39.fingerprint(self.keys["owner"]))

    def restart(self):
        return rooms39.Rooms(self.state, ttl=1800, clock=lambda: self.now, ticks=lambda: self.ticks)

    def read(self, role="owner"):
        return self.rooms.request("/pals", {"op": "read"}, self.keys[role])

    def change(self, op, role="owner", **data):
        body = dict(op=op, data=data, pet="cat04", version=self.read(role)["version"])
        return self.rooms.request("/pals", body, self.keys[role])["pals"][0]

    def test_wall_clock_rollback_cannot_extend_grants(self):
        self.now -= 600
        self.ticks += 1200
        renewed = self.rooms.request("/renew", {}, self.keys["manage"])
        self.assertEqual(renewed["ttl"], 600)
        self.ticks += 600
        with self.assertRaises(PermissionError):
            self.rooms.request("/alive", {}, renewed["owner"])
        self.rooms.sweep()
        self.assertFalse(self.room.path.exists())

    def test_expiry_during_an_operation_discards_the_result_and_purges(self):
        def slow_read(*args):
            self.now += 1800
            return {"report": "Expired"}

        with patch.object(self.room.office, "request", side_effect=slow_read):
            with self.assertRaises(PermissionError):
                self.rooms.request("/desk", {}, self.keys["desk"])
        self.assertFalse(self.room.path.exists())
        self.assertFalse(self.rooms.live)

    def test_interrupted_deletion_is_finished_before_recovery(self):
        self.change("meet", owner=False, nick="Demo")
        self.change("send", topic="note", message="Room only")
        with patch.object(Path, "unlink", side_effect=OSError("temporary I/O failure")):
            with self.assertRaises(OSError):
                self.rooms.request("/close", {}, self.keys["manage"])
        self.assertFalse(self.rooms.cleanup_ok)
        self.assertFalse(self.room.path.exists())
        self.assertTrue(list(self.rooms.folder.glob("*.retiring")))
        recovered = self.restart()
        with self.assertRaises(PermissionError):
            recovered.request("/renew", {}, self.keys["manage"])
        self.assertTrue(recovered.cleanup_ok)
        self.assertFalse(list(self.rooms.folder.iterdir()))

    def test_only_exact_orphan_sidecars_are_retired(self):
        unrelated = self.rooms.folder / "unrelated.sqlite3-wal"
        unrelated.touch()
        main = self.room.path
        orphan = "judge-1800001800-" + "a" * 64 + ".sqlite3"
        for suffix in ("-journal", "-wal", "-shm"):
            (self.rooms.folder / (orphan + suffix)).touch()
        live = self.restart()
        self.assertEqual(set(live.folder.iterdir()), {unrelated, main})
        self.assertEqual(live.request("/renew", {}, self.keys["manage"])["ttl"], 1800)

    def test_studio_session_header_is_confined_to_studio_requests(self):
        for role, route in (("manage", "/renew"), ("manage", "/close"), ("owner", "/begin"),
                            ("audit", "/desk"), ("desk", "/alive")):
            with self.subTest(route=route), self.assertRaises(PermissionError):
                self.rooms.request(route, {}, self.keys[role], "session")
        self.assertEqual(self.read()["pals"], [])

    def test_parallel_shared_confirmations_count_once_across_tabs(self):
        sessions = ["1"*32, "2"*32]
        barrier = Barrier(2)
        with rooms39.selected(self.room.path):
            for n, session in enumerate(sessions):
                support.create_order(support.DB, str(n), 20, session=session, now=self.now)

        def confirm(n):
            with rooms39.selected(self.room.path):
                barrier.wait(timeout=5)
                try:
                    return support.finish_order(support.DB, str(n), "confirmed",
                                                session=sessions[n], now=self.now)
                except support.Limited as blocked:
                    return blocked.reason

        with ThreadPoolExecutor(2) as workers:
            results = list(workers.map(confirm, range(2)))
        self.assertCountEqual(results, ["confirmed", "recent_confirmation"])
        winner = results.index("confirmed")
        other = 1 - winner
        with rooms39.selected(self.room.path):
            report = support.campaign_summary(support.DB, now=self.now)
            self.assertEqual((report["confirmed"], report["pending"], report["net_sen"]), (1, 1, 1840))
            self.assertEqual(report["alerts"], {"recent_confirmation": 1})
            for session in sessions:
                self.assertEqual(support.cooldown_remaining(support.DB, session, now=self.now), 600)
            self.assertEqual(support.finish_order(support.DB, str(winner), "confirmed",
                                                  session=sessions[winner], now=self.now + 1), "confirmed")
            with self.assertRaises(ValueError):
                support.finish_order(support.DB, str(other), "confirmed", session=sessions[winner], now=self.now)
            self.assertEqual(support.finish_order(support.DB, str(other), "cancelled",
                                                  session=sessions[other], now=self.now + 1), "cancelled")

    def test_shared_cooldown_survives_renewal_without_crossing_rooms_or_funds(self):
        who = "a"*32
        with rooms39.selected(self.room.path):
            support.create_order(support.DB, "order", 20, session=who, now=self.now)
            support.finish_order(support.DB, "order", "confirmed", session=who, now=self.now)
            code = receipt36.issue(support.DB, "order", now=self.now)
        self.rooms = self.restart()
        self.keys = self.rooms.request("/renew", {}, self.keys["manage"])
        with rooms39.selected(self.room.path):
            self.assertEqual(receipt36.lookup(support.DB, code, now=self.now)[1], "order")
            with self.assertRaises(support.Limited) as blocked:
                support.create_order(support.DB, "next", 10, session="b"*32, now=self.now + 599)
            self.assertEqual(blocked.exception.retry_after, 1)
            self.assertEqual(support.create_order(support.DB, "next", 10, session="b"*32,
                                                  now=self.now + 600), "pending")
        self.change("meet", nick="Milo", owner=True)
        self.assertEqual(self.change("pledge", gross=2000)["fund"]["held"], 1840)
        other = self.rooms.create()
        with rooms39.selected(self.rooms.lookup(rooms39.fingerprint(other["owner"])).path):
            self.assertEqual(support.cooldown_remaining(support.DB, who, now=self.now), 0)
            with self.assertRaises(ValueError):
                receipt36.lookup(support.DB, code, now=self.now)
            self.assertEqual(support.create_order(support.DB, "order", 20, session=who, now=self.now),
                             "pending")

    def test_last_issue_ends_the_preview_without_a_phantom_due_date(self):
        self.change("meet", nick="Milo", owner=True)
        self.change("schedule", enabled=True)
        for _ in range(12):
            last = self.change("advance")
        self.assertEqual([row["day"] for row in last["letters"]], list(range(360, 0, -30)))
        self.assertIsNone(last["due"])
        self.assertFalse(last["can_schedule"])
        self.assertEqual(last["next_chapter"], 1)
        self.assertEqual(last["active_days"], 1)
        with self.assertRaises(ValueError):
            self.change("advance")
        with self.assertRaises(ValueError):
            self.change("schedule", enabled=True)
        self.assertEqual(len(self.change("send", topic="seat", message="")["letters"]), 13)

    def test_resume_from_a_deleted_room_restores_only_a_public_chapter(self):
        self.change("meet", owner=True, nick="Old name")
        first = self.change("send", topic="note", message="Private note")
        self.assertEqual(first["next_chapter"], 1)
        self.assertNotIn("chapter", first["letters"][0])
        self.change("pledge", gross=2000)
        self.change("schedule", enabled=True)
        sent = self.change("advance")
        self.assertEqual(sent["next_chapter"], 1)
        read = self.change("open", id=sent["letters"][0]["id"])
        self.assertEqual(read["next_chapter"], 2)
        self.rooms.request("/close", {}, self.keys["manage"])
        self.assertFalse(self.room.path.exists())
        self.keys = self.rooms.create()
        fresh = self.change("resume", owner=True, nick="New name", chapter=read["next_chapter"])
        self.assertEqual((fresh["nick"], fresh["day"], fresh["offset"], fresh["next_chapter"]),
                         ("New name", 0, 0, 3))
        self.assertIsNone(fresh["due"])
        self.assertTrue(fresh["can_schedule"])
        self.assertEqual((fresh["active_days"], fresh["pledge_days"]), (1, 0))
        self.assertEqual(fresh["fund"]["orders"], [])
        self.assertEqual(fresh["fund"]["updates"], [])
        letter, = fresh["letters"]
        self.assertEqual((letter["chapter"], letter["day"], letter["topic"], letter["seen"]),
                         (2, 0, "month", True))
        self.assertEqual(letter["lines_en"], mail47.reply_en("cat", True, "month", 1))
        self.assertEqual(letter["lines"], mail47.reply("cat", True, "month", 1))
        self.assertNotIn("Private note", str(fresh))
        for role in ("desk", "audit"):
            self.assertEqual(set(self.read(role)["pals"][0]), {"fund", "draft", "day", "id"})

    def test_resume_requires_a_valid_new_owner_request_and_one_use_revision(self):
        valid = dict(owner=False, nick="River", chapter=5)
        for role in ("audit", "desk"):
            with self.assertRaises(PermissionError):
                self.change("resume", role, **valid)
        for chapter in (0, -1, 13, True, "5", 2.0, None):
            with self.subTest(chapter=chapter), self.assertRaises(ValueError):
                self.change("resume", owner=False, nick="River", chapter=chapter)
        for fields in (dict(owner=False, nick="River"), dict(valid, owner=1),
                       dict(valid, nick=""), dict(valid, code="unneeded"), dict(valid, due=30)):
            with self.assertRaises(ValueError):
                self.change("resume", **fields)
        self.assertEqual(self.read(), {"pals": [], "version": 0})
        result = self.change("resume", **valid)
        self.assertEqual(result["letters"][0]["lines_en"], mail47.reply_en("cat", False, "month", 4))
        with self.assertRaises(ValueError):
            self.change("resume", **valid)
        with self.assertRaises(ValueError):
            self.rooms.request("/pals", dict(op="resume", pet="dog30", data=valid, version=0),
                               self.keys["owner"])
        self.assertEqual(self.read(), {"pals": [result], "version": 1})

    def test_scheduled_mail_continues_after_a_bookmark_without_wrapping(self):
        self.change("resume", owner=True, nick="Milo", chapter=10)
        self.change("schedule", enabled=True)
        first = self.change("advance")
        self.assertEqual(first["due"], 60)
        final = self.change("advance")
        self.assertEqual([l["chapter"] for l in final["letters"]], [12, 11, 10])
        self.assertFalse(final["can_schedule"])
        self.assertIsNone(final["due"])
        self.assertEqual(final["next_chapter"], 11)
        with self.assertRaises(ValueError):
            self.change("schedule", enabled=True)
        read = self.change("open", id=final["letters"][1]["id"])
        self.assertEqual(read["next_chapter"], 12)
        done = self.change("open", id=final["letters"][0]["id"])
        self.assertIsNone(done["next_chapter"])
        self.assertEqual(self.change("advance")["letters"], done["letters"])
        self.assertEqual(self.change("send", topic="seat", message="")["letters"][0]["topic"], "seat")

    def test_final_bookmark_and_end_of_clock_have_separate_limits(self):
        last = self.change("resume", owner=True, nick="Milo", chapter=12)
        self.assertIsNone(last["next_chapter"])
        self.assertFalse(last["can_schedule"])
        with self.assertRaises(ValueError):
            self.change("schedule", enabled=True)
        self.keys = self.rooms.create()
        self.change("meet", owner=False, nick="River")
        for _ in range(12):
            late = self.change("advance")
        self.assertEqual(late["next_chapter"], 1)
        self.assertFalse(late["can_schedule"])
        with self.assertRaises(ValueError):
            self.change("schedule", enabled=True)

    def test_closure_stops_scheduled_mail_but_keeps_direct_replies(self):
        self.change("meet", nick="Milo", owner=True)
        self.change("schedule", enabled=True)
        self.change("closed", "desk")
        self.change("publish", "audit")
        with self.assertRaises(ValueError):
            self.change("advance")
        self.assertIsNone(self.change("send", topic="sun", message="")["due"])

    def test_storage_probe_uses_the_actual_ledger_folder(self):
        probe = run39.Probe(self.rooms, lambda _: "ready")
        with patch.object(run39.tempfile, "TemporaryDirectory", wraps=TemporaryDirectory) as created:
            self.assertEqual(probe.check()[1], 200)
            created.assert_called_once_with(dir=self.rooms.folder)
        self.rooms.cleanup_ok = False
        self.assertEqual(probe.check()[1], 503)

    def test_incomplete_body_cannot_create_a_room(self):
        from src.asgi55 import Application
        request = Application(Mock(), {"127.0.0.1:8739"}, {}, Mock())
        scope = dict(type="http", method="POST", path="/room", raw_path=b"/room", query_string=b"",
                     headers=[(b"host", b"127.0.0.1:8739"), (b"origin", b"http://127.0.0.1:8739"),
                              (b"content-type", b"application/json"), (b"content-length", b"3")])
        send = AsyncMock()
        receive = AsyncMock(return_value={"type": "http.request", "body": b"{}"})
        asyncio.run(request(scope, receive, send))
        self.assertEqual(send.await_args_list[0].args[0]["status"], 400)
        request.rooms.request.assert_not_called()
