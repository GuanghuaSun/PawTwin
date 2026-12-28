"""Bounded SQLite fault tests with synthetic inputs and a temporary in-memory key."""
from collections import deque
from concurrent.futures import CancelledError
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Event, Thread, current_thread
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src import competition_flow as flow, print_store58 as store, vault59


class FaultProfile(dict):
    """Reject one optional measurement. The real SQLite call still runs."""
    def __init__(self, field):
        super().__init__()
        self.field = field
        self.tripped = False

    def __setitem__(self, key, value):
        if key == self.field and not self.tripped:
            self.tripped = True
            raise MemoryError("injected timing fault")
        super().__setitem__(key, value)

    def update(self, *args, **kwargs):
        for k, v in dict(*args, **kwargs).items():
            self[k] = v


class QueueSafety(TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(vault59.mounted(vault59.Vault(secrets.token_bytes(32))))
        self.db = store.PrintStore(root, clock=lambda: 1000.)
        with self.db.access() as conn:
            conn.execute("CREATE TABLE committed (who TEXT NOT NULL UNIQUE)")
        self.called = []
        # Bound unbounded waits even on a broken implementation.
        wait = self.db.changed.wait
        def bounded(timeout=None):
            if timeout is not None:
                return wait(timeout)
            if not wait(4):
                raise AssertionError("a queue waiter was not notified")
            return True
        self.enterContext(patch.object(self.db.changed, "wait", bounded))

    def rows(self):
        with self.db.access() as conn:
            return [r[0] for r in conn.execute("SELECT who FROM committed ORDER BY rowid")]

    def apply(self, who):
        def insert(conn):
            self.called.append(who)
            conn.execute("INSERT INTO committed VALUES(?)", (who,))
            return who
        return insert

    def interrupted(self, error):
        with patch.object(self.db.changed, "wait_for", side_effect=error):
            with self.assertRaises(type(error)):
                self.db._write(self.apply("removed"))
        self.assertEqual(self.db._write(self.apply("later")), "later")
        self.assertEqual(self.called, ["later"])
        self.assertEqual(self.rows(), ["later"])

    def test_wait_memory_error_withdraws_unclaimed_request(self):
        self.interrupted(MemoryError())

    def test_wait_cancellation_withdraws_unclaimed_request(self):
        self.interrupted(CancelledError())

    def test_apply_fails_before_commit_and_rolls_back(self):
        def fail(conn):
            self.apply("failed")(conn)
            raise MemoryError("injected after insert")
        with self.assertRaises((MemoryError, sqlite3.OperationalError)):
            self.db._write(fail)
        self.assertEqual(self.called, ["failed"])
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.db._write(self.apply("next")), "next")
        self.assertEqual(self.rows(), ["next"])

    def test_take_batch_keeps_original_until_handoff(self):
        pending = deque(object() for _ in range(store.BATCH + 2))
        before = tuple(pending)
        group, rest = store._take_batch(pending)
        self.assertEqual(tuple(pending), before)
        self.assertEqual(group, before[:store.BATCH])
        self.assertIsInstance(rest, deque)
        self.assertEqual(tuple(rest), before[store.BATCH:])

    def three_writers(self, *, fail_batch=False, rollback=False):
        # Park the first writer until two real followers have joined the same batch.
        roles = ("leader", "second", "third")
        joined = {k: Event() for k in roles}
        entered, injected = Event(), Event()
        condition = self.db.changed
        wait_for = condition.wait_for
        take = store._take_batch
        result = {}

        def grouped(predicate, timeout=None):
            who = current_thread().name
            if not joined[who].is_set():
                joined[who].set()
                condition.notify_all()
                if who == "leader":
                    self.assertTrue(wait_for(joined["third"].is_set, 4))
                elif who == "second" and not fail_batch:
                    # Wake *during* a transaction, after the second writer was claimed.
                    self.assertTrue(wait_for(entered.is_set, 4))
                    injected.set()
                    raise MemoryError("injected after handoff")
            return wait_for(predicate, timeout)

        def select(pending):
            group, rest = take(pending)
            if fail_batch and not injected.is_set():
                self.assertEqual(len(group), 3)
                injected.set()
                raise MemoryError("injected before handoff")
            return group, rest

        def invoke(who):
            def write(conn):
                value = self.apply(who)(conn)
                if not fail_batch and who == "leader":
                    with condition:
                        entered.set()
                        condition.notify_all()
                    self.assertTrue(injected.wait(4))
                if rollback and who == "third":
                    raise sqlite3.OperationalError("injected before commit")
                return value
            try:
                result[who] = self.db._write(write)
            except BaseException as exc:
                result[who] = exc

        threads = [Thread(target=invoke, args=(k,), name=k, daemon=True) for k in roles]
        with patch.object(condition, "wait_for", grouped), patch.object(store, "_take_batch", select):
            for t in threads:
                t.start()
                self.assertTrue(joined[t.name].wait(4))
            for t in threads:
                t.join(timeout=6)
                self.assertFalse(t.is_alive(), "stranded writer")
        self.assertTrue(injected.is_set())
        self.assertEqual(set(result), set(roles))
        return result

    def test_batch_construction_failure_wakes_two_waiters(self):
        result = self.three_writers(fail_batch=True)
        self.assertIsInstance(result["leader"], MemoryError)
        self.assertEqual([result["second"], result["third"]], ["second", "third"])
        self.assertEqual(self.called, ["second", "third"])
        self.assertEqual(self.rows(), self.called)

    def test_claimed_waiter_gets_committed_outcome_once(self):
        result = self.three_writers()
        self.assertEqual(result, {name:name for name in ("leader", "second", "third")})
        self.assertEqual(self.called, ["leader", "second", "third"])
        self.assertEqual(self.rows(), self.called)

    def test_claimed_waiter_gets_rollback_without_replay(self):
        result = self.three_writers(rollback=True)
        for error in result.values():
            self.assertIsInstance(error, sqlite3.OperationalError)
        self.assertEqual(self.called, ["leader", "second", "third"])
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.db._write(self.apply("next")), "next")
        self.assertEqual(self.rows(), ["next"])

    def queued(self, profile, session="owner"):
        binding = store.Delivery(self.db, "room", "owner", session, 1800)
        job = flow._PrintJob(0, "Milo", "forest", "postcard", "Hi", "en", 1)
        job.store, job.profile = self.db, profile
        profile["snap"] = monotonic()
        job.ticket = self.db.save(binding, job, (b"{}", b"rgb"))
        profile["saved"] = monotonic()
        self.assertEqual(job.identity[1], job.ticket)
        return job

    def render(self, job, cancelled=False):
        permit = BoundedSemaphore(1)
        self.assertTrue(permit.acquire(False))
        photo = Image.new("RGB", (64,64), "green")
        self.addCleanup(photo.close)
        with patch.object(flow, "render_print", return_value=b"fixture") as draw:
            result = flow._render(job, photo, 0, None, photo, "Maple", [], permit)
        self.assertEqual(draw.call_count, 0 if cancelled else 1)
        self.assertTrue(permit.acquire(False))
        self.assertFalse(permit.acquire(False))
        permit.release()
        if cancelled:
            self.assertEqual(result, ("print_timeout", None))
            return
        self.assertEqual(result, ("", b"fixture"))
        self.assertEqual(set(job.timing), {"waitMs", "renderMs"})
        self.assertFalse(self.db.start(job.ticket))
        with self.db.access() as conn:
            row = conn.execute("SELECT state,attempts,jpeg FROM jobs WHERE id=?", (job.ticket,)).fetchone()
            self.assertEqual((row["state"], row["attempts"]), ("ready", 1))
            self.assertEqual(self.db.vault.open(row["jpeg"], *job.identity, "jpeg"), b"fixture")

    def test_cancelled_job_only_drops_its_own_ticket(self):
        job = self.queued({}, "cancelled")
        other = self.queued({}, "retained")
        job.discarded.set()
        self.render(job, cancelled=True)
        with self.db.access() as conn:
            self.assertEqual([row[0] for row in conn.execute("SELECT id FROM jobs")], [other.ticket])
        self.assertTrue(self.db.start(other.ticket))

    def check_optional(self, *names):
        for name in names:
            with self.subTest(field=name):
                profile = FaultProfile(name)
                job = self.queued(profile)
                self.render(job)
                self.assertTrue(profile.tripped)

    def test_postcommit_save_timing_fault_preserves_ticket(self):
        self.check_optional("saveLocked", "saveCommit", "saveBatch")

    def test_postcommit_finish_timing_fault_preserves_jpeg(self):
        self.check_optional("finishLocked", "finishCommit", "finishBatch")

    def test_optional_seal_timing_does_not_abort_write(self):
        self.check_optional("seal", "sealed")

    def test_render_degrades_if_timing_is_incomplete(self):
        job = self.queued({})
        del job.profile["snap"]
        self.render(job)

    def test_render_degrades_on_optional_timing_failure(self):
        self.check_optional("picked", "draw")

    def test_render_keeps_basic_durations_if_final_summary_fails(self):
        class RefuseRead(dict):
            tripped = False

            def __getitem__(self, key):
                if key == "finishCommit":
                    self.tripped = True
                    raise MemoryError("injected summary read fault")
                return super().__getitem__(key)

        profile = RefuseRead()
        self.render(self.queued(profile))
        self.assertTrue(profile.tripped)
