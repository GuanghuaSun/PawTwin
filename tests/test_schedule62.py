"""Deterministic worker pickup, cancellation and gallery-only cache tests."""
from collections import OrderedDict
from concurrent.futures import Future
from threading import Barrier, BoundedSemaphore, Event
from time import monotonic
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src import print_schedule62 as schedule, prints45 as art


def entry(kind, queued=100.):
    job = SimpleNamespace(kind=kind, queued=queued, discarded=Event(), profile={})
    return schedule.Entry(None,(job,),Future())


class Scheduling(TestCase):
    def test_equal_work_stays_fifo(self):
        queue = [entry("poster") for _ in range(5)]
        self.assertEqual(queue.copy(), [schedule.pick(queue,100) for _ in range(5)])

    def test_no_second_pass(self):
        head = entry("wallpaper")
        queue = [head,entry("poster"),entry("poster"),entry("poster")]
        self.assertEqual(schedule.pick(queue,100).job.profile["overtakes"],1)
        self.assertEqual(head.passes,1)
        self.assertIs(schedule.pick(queue,100),head)

    def test_short_work_alongside_busy_poster(self):
        q = [entry("poster"),entry("wallpaper"),entry("postcard")]
        self.assertEqual(schedule.pick(q,100,True).job.kind,"wallpaper")
        self.assertEqual(schedule.pick(q,100,True).job.kind,"poster")

    def test_no_distant_jump(self):
        q = [entry("wallpaper"),entry("postcard"),entry("poster")]
        self.assertEqual(schedule.pick(q,100).job.kind,"wallpaper")

    def test_already_waiting_job_cannot_be_passed(self):
        old = entry("wallpaper",99.5)
        queue = [old,entry("poster")]
        self.assertIs(schedule.pick(queue,100),old)

    def test_deadline_fence_protects_late_admissions(self):
        # A slower save can put an older ticket behind a newer one.
        old = entry("postcard",99.)
        queue = [entry("wallpaper"),old,entry("poster")]
        self.assertEqual(schedule.pick(queue,100).job.kind,"wallpaper")
        self.assertIs(schedule.pick(queue,100),old)

    def test_discarded_head_drains_before_bypasses(self):
        head = entry("wallpaper")
        head.job.discarded.set()
        queue = [head,entry("poster")]
        self.assertIs(schedule.pick(queue,100),head)

    def saturated(self):
        pool = schedule.PrintPool()
        self.addCleanup(pool.shutdown)
        barrier, resume = Barrier(3,timeout=8), Event()
        self.addCleanup(resume.set)
        def hold():
            barrier.wait()
            resume.wait(8)
        for _ in range(2):
            pool.submit(hold)
        barrier.wait()
        return pool,resume

    def test_result_follows_job_not_worker_order(self):
        pool,resume = self.saturated()
        slots = BoundedSemaphore(4)
        def run(job, i, permit):
            permit.release()
            return i
        calls = []
        for i,kind in enumerate(["wallpaper","poster","poster","postcard"]):
            self.assertTrue(slots.acquire(False))
            job = entry(kind,monotonic()).job
            calls.append(pool.submit(run,job,i,slots))
        resume.set()
        self.assertEqual([f.result(5) for f in calls],list(range(4)))
        self.assertTrue(all(slots.acquire(False) for _ in range(4)))

    def test_cancel_during_shutdown_does_not_leak_slots(self):
        pool,resume = self.saturated()
        slots = BoundedSemaphore(1)
        self.assertTrue(slots.acquire(False))
        job = entry("poster",monotonic()).job
        result = pool.submit(lambda *a: self.fail("ran cancelled work"), job, slots)
        pool.shutdown(wait=False,cancel_futures=True)
        self.assertTrue(result.cancelled())
        self.assertTrue(slots.acquire(False))
        self.assertFalse(slots.acquire(False))
        with self.assertRaises(RuntimeError):
            pool.submit(lambda *a: None,job,slots)
        resume.set()


class ReferenceLayers(TestCase):
    def setUp(self):
        self.enterContext(patch.multiple(art,_PLATES=OrderedDict(),_plate_size=0))
        self.src = Image.new("RGB",(60,72),"blue")
        self.src._pawtwin_reference = SimpleNamespace(pixels="synthetic",open=self.src.copy)
        self.spec = (64,80,4,2,art.EDITION["forest"],True)

    def test_no_upload_or_left_side_cache(self):
        out = Image.new("RGB",(180,180))
        art._photo(out,self.src,90,90,*self.spec)
        art._photo(out,self.src.copy(),90,90,*self.spec,right=True)
        self.assertFalse(art._PLATES)
        self.assertEqual(art._plate_size,0)

    def test_hit_matches_cold_and_respects_tape_color(self):
        out,expected = [Image.new("RGB",(180,180)) for _ in range(2)]
        art._photo(expected,self.src.copy(),90,90,*self.spec)
        for hit in (0,1):
            stats = {}
            out = Image.new("RGB",(180,180))
            art._photo(out,self.src,90,90,*self.spec,right=True,profile=stats)
            self.assertEqual(stats.get("plateHit",0),hit)
            self.assertEqual(out.tobytes(),expected.tobytes())
        art._photo(out,self.src,90,90,*self.spec[:4],art.EDITION["night"],True,right=True)
        self.assertEqual(len(art._PLATES),2)

    def test_bounded_cache_reclaims_layers_and_skips_oversize(self):
        asset = self.src._pawtwin_reference
        art._reference_plate(asset,self.spec,None)
        cap = art._plate_size
        with patch.object(art,"_PLATE_LIMIT",cap):
            for i in range(4):
                art._reference_plate(SimpleNamespace(pixels=str(i),open=self.src.copy),self.spec,None)
            self.assertEqual(len(art._PLATES),1)
            self.assertEqual(art._plate_size,cap)
            art._reference_plate(asset,(200,200,*self.spec[2:]),None)
            self.assertEqual(art._plate_size,cap)
            self.assertEqual(next(iter(art._PLATES))[0],"3")

    def test_large_scan_keeps_the_small_layer_under_one_shared_cap(self):
        small = Image.new("RGBA",(320,320))
        big = Image.new("RGBA",(1040,1024))
        with patch.object(art,"_PLATE_LIMIT",5*1024*1024), \
             patch.object(art,"_make_layer",side_effect=[small,big,big.copy()]):
            for name in ("small","big-1","big-2"):
                art._reference_plate(SimpleNamespace(pixels=name,open=self.src.copy),self.spec,None)
            self.assertEqual([k[0] for k in art._PLATES],["small","big-2"])
            self.assertLessEqual(art._plate_size,art._PLATE_LIMIT)
