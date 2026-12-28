"""Bounded print queue, session isolation and recovery without any production data."""
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore, Event
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src import competition_flow as f


class PrintQueueTests(TestCase):
    def setUp(self):
        self.started, self.release = Event(), Event()
        self.names = []
        def draw(q, m, name, *_args, **_kw):
            self.names.append(name)
            self.started.set()
            if not self.release.wait(4):
                raise RuntimeError("test latch")
            return ("jpeg-"+name).encode()
        self.enterContext(patch.object(f.gallery27, "card_credit", return_value=("a","b")))
        self.enterContext(patch.object(f.Studio, "_limited", return_value=False))
        self.enterContext(patch.object(f.Studio, "_cooldown", return_value=0))
        self.enterContext(patch.object(f.search, "status", return_value="ready"))
        self.draw = self.enterContext(patch.object(f, "render_print", side_effect=draw))
        self.enterContext(patch.object(f, "_PRINT_SLOT", BoundedSemaphore(6)))
        worker = self.enterContext(ThreadPoolExecutor(max_workers=1))
        self.enterContext(patch.object(f, "_RENDERER", worker))
        self.addCleanup(self.release.set)

    def submit(self, name="Milo", **framing):
        img = Image.new("RGB",(256,180))
        s = f.Studio(stage="matches", species="cat", source="upload", photo=img, **framing,
                     choices=[dict(file="cat/cat04.jpg", credit={}, image=img,
                                   score=.9, name="Maple", url="preview")])
        self.assertTrue(s.dispatch(dict(type="pick",revision=0,index=0,name=name,deferPrint=True)))
        return s

    def finish(self, s):
        s._print_job.result.result(timeout=3)
        return s.view()

    def test_selected_square_survives_queue(self):
        self.release.set()
        s = self.submit(crop=15, focus=(400, 500))
        self.assertEqual(self.finish(s)["stage"],"card")
        self.assertEqual(self.draw.call_args.args[0].size, (126,126))

    def test_full_queue_releases_slots_in_order(self):
        items = [self.submit("Pet"+str(i)) for i in range(7)]
        self.assertTrue(self.started.wait(1))
        self.assertEqual(items[0].view()["printState"],"rendering")
        self.assertEqual(items[5].view()["printState"],"queued")
        self.assertEqual(items[6].view()["error"],"busy")
        self.assertIsNone(items[6]._print_job)
        self.release.set()
        for i,s in enumerate(items[:6]):
            self.assertEqual(self.finish(s)["stage"],"card")
            self.assertEqual(s.card, ("jpeg-Pet"+str(i)).encode())
        self.assertEqual(self.names, ["Pet"+str(i) for i in range(6)])
        self.assertTrue(items[6].dispatch(dict(type="pick", revision=1, index=0, name="Retry", deferPrint=True)))
        self.assertEqual(self.finish(items[6])["printRevision"],2)
        self.assertEqual(self.names[-1],"Retry")

    def test_no_replay_or_duplicate_charge_on_poll(self):
        s = self.submit()
        self.assertTrue(self.started.wait(1))
        for _ in range(5):
            self.assertEqual(set(s.view()), {"stage","revision","lang","error","printState"})
            self.assertFalse(s.dispatch(dict(type="pick", revision=1, index=0)))
        self.assertFalse(s.dispatch(dict(type="open", revision=1, amount=20)))
        self.assertEqual(s.revision,1)
        self.release.set()
        v = self.finish(s)
        self.assertEqual(v["printRevision"],1)
        self.assertIsNone(s.view(known_print=1)["card"])
        self.assertEqual(self.draw.call_count,1)
        self.assertEqual(s.order,"")
        self.assertEqual(set(v["printTiming"]),{"waitMs","renderMs"})

    def test_reset_invalidates_running_and_queued_work(self):
        first = self.submit("A")
        self.assertTrue(self.started.wait(1))
        other = self.submit("B")
        pending = [i._print_job for i in (first, other)]
        for s in (first,other):
            self.assertTrue(s.dispatch(dict(type="reset",revision=1)))
            self.assertIsNone(s._print_job)
        self.release.set()
        for job in pending:
            self.assertIsNone(job.result.result(timeout=3)[1])
        self.assertEqual(self.names,["A"])
        self.assertEqual((first.card,other.card),(b"",b""))

    def test_queue_deadline_expires_without_render(self):
        blocker = self.submit("A")
        self.assertTrue(self.started.wait(1))
        s = self.submit("B")
        s._print_job.queued -= f._QUEUE_LIMIT+1
        self.release.set()
        self.finish(blocker)
        self.assertEqual(self.finish(s)["error"],"print_timeout")
        self.assertEqual(self.names,["A"])
        self.assertEqual(s.stage,"matches")

    def test_result_deadline_prevents_late_attachment(self):
        s = self.submit()
        self.assertTrue(self.started.wait(1))
        job = s._print_job
        job.queued -= f._RESULT_LIMIT+1
        self.assertEqual(s.view()["error"],"print_timeout")
        self.release.set()
        self.assertIsNone(job.result.result(timeout=3)[1])
        self.assertEqual(s.card,b"")

    def test_style_failure_preserves_committed_artwork(self):
        self.release.set()
        s = self.submit()
        self.finish(s)
        self.draw.side_effect = RuntimeError("sensitive error text")
        self.assertTrue(s.dispatch(dict(type="style",name="Bean",revision=1,deferPrint=True)))
        view = self.finish(s)
        self.assertEqual((view["error"],view["printRevision"],view["name"]),("print_failed",1,"Milo"))
        self.assertNotIn("sensitive",str(view))
        self.assertEqual(s.card,b"jpeg-Milo")

    def test_blocked_submit_releases_permit(self):
        with patch.object(f._RENDERER,"submit",side_effect=RuntimeError):
            for _ in range(8):
                self.assertEqual(self.submit().error,"busy")
        self.release.set()
        self.assertEqual(self.finish(self.submit())["stage"],"card")
