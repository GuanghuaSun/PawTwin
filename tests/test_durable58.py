"""Durable-delivery tests use only short-lived synthetic pixels."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import sqlite3
import secrets
from src import vault59
import time
import unittest
from unittest.mock import patch

from PIL import Image

from src import competition_flow as f, rooms39 as r, print_store58 as store


class DurableInboxTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(vault59.mounted(vault59.Vault(secrets.token_bytes(32))))
        self.enterContext(r.routing())
        self.now=time.time()
        self.enterContext(patch.object(f,"samples",return_value={}))
        self.enterContext(patch.object(f.search,"verified_credits",side_effect=lambda names:[{} for _ in names]))
        self.enterContext(patch.object(f.gallery27,"card_credit",return_value=("photo","credit")))
        self.enterContext(patch.object(f.Studio,"_cooldown",return_value=0))
        self.enterContext(patch.object(f.Studio,"_limited",return_value=False))
        self.enterContext(patch.object(f.search,"status",return_value="ready"))
        self.engine=self.enterContext(patch.object(f.search,"get_engine")).return_value
        self.engine.candidate.return_value=(Image.new("RGB",(148,116)),"preview")
        self.draw=self.enterContext(patch.object(f,"render_print",return_value=b"test-jpeg"))
        pool=self.enterContext(ThreadPoolExecutor(max_workers=1))
        self.enterContext(patch.object(f,"_RENDERER",pool))
        self.rooms=self.restart()
        self.keys=self.rooms.create()
        self.owner=self.keys["owner"]
        self.session=self.rooms.request("/begin",{},self.owner)["token"]
        self.job=self.studio(self.rooms)
        self.job.stage="matches"
        self.job.species="cat"
        self.job.source="upload"
        self.job.crop=15
        self.job.focus=(300,500)
        self.job.photo=Image.new("RGB",(256,180),(71,42,18))
        self.job.photo.info["comment"]="never save metadata"
        pet=next(k for k in f.NAMES if k.startswith("cat"))
        self.job.choices=[dict(file=f"cat/{pet}.jpg",image=Image.new("RGB",(148,116)),
                               name=f.NAMES[pet],score=.86,credit={},url="preview")]

    def restart(self):
        rooms=r.Rooms(self.root,clock=lambda:self.now)
        rooms.enable_prints()
        return rooms

    def studio(self,rooms):
        return rooms.live[r.fingerprint(self.keys["manage"])].owners.live[r.fingerprint(self.session)].studio

    def rows(self):
        with self.rooms.prints.access() as db:
            return [dict(row) for row in db.execute("SELECT * FROM jobs ORDER BY id")]

    def empty(self):
        self.assertEqual(self.rows(),[])
        with self.rooms.prints.access() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM inputs").fetchone()[0],0)

    def start(self):
        self.assertTrue(self.job.dispatch(dict(type="pick",revision=0,index=0,deferPrint=True,name="Pebble")))

    def finish(self):
        self.start()
        self.job._print_job.result.result(timeout=4)
        return self.job.view()

    def test_local_breakdown_only_when_explicit(self):
        with patch.dict("os.environ", PAWTWIN_PRINT_PROFILE="1"):
            timing = self.finish()["printTiming"]
        parts = ("snapshotMs","lockMs","sealMs","saveMs","dispatchMs")
        counts = {k:timing.pop(k) for k in ("saveBatch","finishBatch")}
        self.assertEqual(counts,{"saveBatch":1,"finishBatch":1})
        self.assertEqual(timing.pop("overtakes"),0)
        self.assertEqual(timing.pop("plateHit"),0)
        self.assertAlmostEqual(timing["queueMs"]+timing["claimMs"],timing["dispatchMs"],delta=.005)
        self.assertAlmostEqual(timing["layoutMs"]+timing["encodeMs"],timing["renderMs"],delta=.005)
        self.assertEqual(set(timing), {*parts,"waitMs","renderMs","finishMs","saveCommitMs",
                                      "finishSealMs","finishLockMs","finishCommitMs",
                                      "queueMs","claimMs","layoutMs","encodeMs","drawCpuMs"})
        self.assertTrue(all(isinstance(t,float) and t>=0 for t in timing.values()))
        self.assertLessEqual(timing["saveCommitMs"],timing["saveMs"]+.005)
        self.assertLessEqual(sum(timing[k] for k in ("finishSealMs","finishLockMs","finishCommitMs")),
                             timing["finishMs"]+.005)
        self.assertAlmostEqual(sum(timing[k] for k in parts),timing["waitMs"],delta=.005)
        # A recovered ready item keeps its original public schema.
        view = self.studio(self.restart()).view()
        self.assertEqual(set(view["printTiming"]),{"waitMs","renderMs"})

    def test_no_profile_in_ordinary_browser_payload(self):
        with patch.dict("os.environ", PAWTWIN_PRINT_PROFILE="off"):
            self.assertEqual(set(self.finish()["printTiming"]),{"waitMs","renderMs"})

    def test_acknowledgement_and_credential_boundaries(self):
        self.assertEqual(self.finish()["stage"],"card")
        row,=self.rows()
        self.assertEqual((row["state"],row["attempts"]),("ready",1))
        self.assertNotIn(b"test-jpeg",row["jpeg"])
        self.assertEqual(self.rooms.prints.vault.open(row["jpeg"],*store.context(row),"jpeg"),b"test-jpeg")
        db=self.rooms.prints.path
        self.assertEqual(db.stat().st_mode & 0o777,0o600)
        for value in [self.session,*[self.keys[k] for k in r.SCOPES],"never save metadata"]:
            self.assertNotIn(value.encode(),db.read_bytes())
        with self.rooms.prints.access() as conn:
            self.assertEqual(conn.execute("SELECT length(pixels) FROM inputs").fetchone()[0],126*126*3+vault59.OVERHEAD)
        for key in [0,2,True,"1"]:
            with self.assertRaises(ValueError):
                self.rooms.request("/view",{"ackPrint":key},self.owner,self.session)
        for bad in [self.keys["audit"],self.keys["desk"]]:
            with self.assertRaises(PermissionError):
                self.rooms.request("/view",{"ackPrint":1},bad,self.session)
        self.assertEqual(self.rows(),[row])
        for _ in range(2):
            self.assertEqual(self.rooms.request("/view",{"ackPrint":1},self.owner,self.session),{"ok":True})
        self.empty()

    def test_lost_reply_recovers_without_redraw(self):
        view=self.finish()
        new=self.restart()
        for key in ("audit","desk"):
            with self.assertRaises(PermissionError):
                new.request("/alive",{},self.keys[key])
        with self.assertRaises(PermissionError):
            new.request("/view",{},self.owner,self.keys["manage"])
        recovered=new.request("/view",dict(waitPrint=True),self.owner,self.session)["view"]
        self.assertEqual(recovered["card"],view["card"])
        self.assertEqual(self.draw.call_count,1)
        self.assertEqual(self.studio(new).selection().size,(126,126))
        self.assertTrue(self.studio(new).preview)
        new.request("/view",dict(ackPrint=1),self.owner,self.session)
        self.empty()
        with self.assertRaises(PermissionError):
            self.restart().request("/view",{},self.owner,self.session)

    def test_interrupted_render_resumes_only_once(self):
        self.finish()
        with self.rooms.prints.access() as db:
            db.execute("UPDATE jobs SET state='running',jpeg=NULL,image_hash=NULL")
        new=self.restart()
        self.studio(new)._print_job.result.result(timeout=4)
        self.assertEqual(self.rows()[0]["attempts"],2)
        self.assertEqual(self.draw.call_count,2)
        self.assertEqual(self.draw.call_args.args[0].size,(126,126))

    def test_no_boundless_crash_loop(self):
        self.finish()
        with self.rooms.prints.access() as db:
            db.execute("UPDATE jobs SET state='running',attempts=?",(store.MAX_ATTEMPTS,))
        self.restart()
        self.empty()
        self.assertEqual(self.draw.call_count,1)

    def test_reset_during_render_fences_late_result(self):
        entered,release=Event(),Event()
        def block(*args,**kw):
            entered.set()
            release.wait(4)
            return b"late"
        self.draw.side_effect=block
        self.addCleanup(release.set)
        self.start()
        self.assertTrue(entered.wait(2))
        pending=self.job._print_job
        self.assertEqual(self.rows()[0]["state"],"running")
        self.job.dispatch(dict(type="reset",revision=1))
        release.set()
        self.assertIsNone(pending.result.result(timeout=3)[1])
        self.empty()

    def _check_slots(self, expected):
        # Count permits through the public API, then restore them for the next attempt.
        available = sum(f._PRINT_SLOT.acquire(False) for _ in range(7))
        for _ in range(available):
            f._PRINT_SLOT.release()
        self.assertEqual(available,expected)

    def _retry_after_pressure(self, target, operation):
        with patch.object(f,"_PRINT_SLOT",f.BoundedSemaphore(6)):
            with patch.object(target,operation,side_effect=MemoryError) as rejected:
                for rev in range(7):
                    self.assertTrue(self.job.dispatch(dict(type="pick",revision=rev,index=0,deferPrint=True)))
                    self.assertEqual(self.job.error,"print_storage")
                    self.assertIsNone(self.job._print_job)
                    self._check_slots(6)
                    self.empty()
                self.assertEqual(rejected.call_count,7)
            self.assertFalse(self.draw.called)
            self.assertFalse(self.job.dispatch(dict(type="pick",revision=6,index=0,deferPrint=True)))
            self.assertTrue(self.job.dispatch(dict(type="pick",revision=7,index=0,deferPrint=True)))
            self.job._print_job.result.result(timeout=5)
            self.assertEqual(self.job.view()["stage"],"card")
            self.assertEqual(self.draw.call_count,1)
            self._check_slots(6)
            self.job.acknowledge(8)
            self.empty()

    def test_memory_pressure_during_snapshot(self):
        self._retry_after_pressure(store,"snapshot")

    def test_memory_pressure_before_save(self):
        self._retry_after_pressure(self.rooms.prints,"save")

    def test_memory_pressure_during_worker_submission(self):
        pool=f.PrintPool()
        self.addCleanup(pool.shutdown)
        with patch.object(f,"_RENDERER",pool):
            self._retry_after_pressure(pool.pool,"submit")
            self.assertFalse(pool.pending)

    def test_memory_pressure_after_handoff_does_not_revoke_work(self):
        started, resume = Event(), Event()
        def draw(*args,**kwargs):
            started.set()
            if not resume.wait(8):
                raise RuntimeError("Worker remained blocked")
            return b"test-jpeg"
        self.draw.side_effect=draw
        submit=self.job._submit
        def accepted(job,credits):
            submit(job,credits)
            raise MemoryError
        with patch.object(f,"_PRINT_SLOT",f.BoundedSemaphore(6)):
            try:
                with patch.object(self.job,"_submit",side_effect=accepted), self.assertRaises(MemoryError):
                    self.start()
                self.assertTrue(started.wait(5))
                self._check_slots(5)
                self.assertFalse(self.job.dispatch(dict(type="pick",revision=1,index=0,deferPrint=True)))
                row,=self.rows()
                self.assertEqual(row["state"],"running")
            finally:
                resume.set()
            self.job._print_job.result.result(timeout=5)
            self._check_slots(6)
            self.assertEqual(self.job.view()["stage"],"card")
            self.assertEqual(self.draw.call_count,1)
            self.job.acknowledge(1)
            self.empty()

    def test_recovery_submission_failure_preserves_pending_ticket(self):
        job=f._PrintJob(0,"Pebble","forest","postcard","Hello","en",self.job.revision)
        job.ticket=self.rooms.prints.save(self.job._delivery,job,store.snapshot(self.job,job))
        with patch.object(f,"_PRINT_SLOT",f.BoundedSemaphore(6)):
            with patch.object(f._RENDERER,"submit",side_effect=MemoryError), self.assertRaises(MemoryError):
                self.job.resume(job,False)
            self._check_slots(6)
            row,=self.rows()
            self.assertEqual((row["state"],row["id"]),("queued",job.ticket))
            self.assertFalse(self.draw.called)
            self.job.resume(job,False)
            job.result.result(timeout=5)
            self._check_slots(6)
            self.assertEqual(self.draw.call_count,1)
            self.assertEqual(self.rows()[0]["state"],"ready")

    def test_sync_submission_failure_does_not_consume_slot(self):
        with patch.object(f,"_PRINT_SLOT",f.BoundedSemaphore(6)):
            with patch.object(f._RENDERER,"submit",side_effect=MemoryError):
                self.assertTrue(self.job.dispatch(dict(type="pick",revision=0,index=0)))
            self.assertEqual(self.job.error,"busy")
            self.assertIsNone(self.job._print_job)
            self.assertFalse(self.draw.called)
            self._check_slots(6)
            self.empty()

    def test_recovery_post_submit_error_cannot_double_release(self):
        job=f._PrintJob(0,"Pebble","forest","postcard","Hello","en",self.job.revision)
        job.ticket=self.rooms.prints.save(self.job._delivery,job,store.snapshot(self.job,job))
        submit=self.job._submit
        def accepted(current,credits):
            submit(current,credits)
            current.result.result(timeout=5)
            raise MemoryError
        with patch.object(f,"_PRINT_SLOT",f.BoundedSemaphore(6)):
            with patch.object(self.job,"_submit",side_effect=accepted), self.assertRaises(MemoryError):
                self.job.resume(job,False)
            self._check_slots(6)
            self.assertEqual(self.draw.call_count,1)
            row,=self.rows()
            self.assertEqual((row["state"],row["attempts"]),("ready",1))

    def test_disk_error_never_announces_queued(self):
        with patch.object(self.rooms.prints,"save",side_effect=sqlite3.OperationalError("disk")):
            self.start()
        self.assertIsNone(self.job._print_job)
        self.assertEqual(self.job.error,"print_storage")
        self.assertFalse(self.draw.called)
        self.empty()

    def test_expiry_even_after_downtime(self):
        self.finish()
        self.now+=601
        self.restart()
        self.empty()

    def test_online_expiry_removes_unclaimed_print(self):
        self.finish()
        self.now+=601
        self.rooms.sweep()
        self.empty()

    def test_corrupt_inputs_and_bad_output_are_never_published(self):
        self.finish()
        with self.rooms.prints.access() as db:
            db.execute("UPDATE inputs SET checksum='damaged'")
        self.restart()
        self.empty()

    def test_corrupt_ready_jpeg_cannot_be_claimed(self):
        self.finish()
        with self.rooms.prints.access() as db:
            db.execute("UPDATE jobs SET jpeg=?",(b"other",))
        self.restart()
        self.empty()

    def test_stale_receipt_or_action_does_not_remove_new_image(self):
        self.finish()
        self.job.dispatch(dict(type="style",revision=1,deferPrint=True,name="Lily"))
        self.job._print_job.result.result(timeout=4)
        self.assertEqual(self.job.view()["printRevision"],2)
        self.assertFalse(self.job.dispatch(dict(type="choose",revision=1)))
        with self.assertRaises(ValueError):
            self.job.acknowledge(1)
        self.assertEqual(self.rows()[0]["revision"],2)
        self.job.acknowledge(2)
        self.empty()

    def test_role_rotation_and_close(self):
        self.finish()
        self.rooms.request("/renew",{},self.keys["manage"])
        self.empty()
        with self.assertRaises(PermissionError):
            self.rooms.request("/view",{},self.owner,self.session)
        self.rooms.request("/close",{},self.keys["manage"])
        self.assertFalse(self.restart().live)
