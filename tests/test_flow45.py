"""Guard the lifecycle and disclosure boundaries of the RC6 portrait studio."""
from unittest import TestCase
from unittest.mock import patch, Mock

from PIL import Image

from src import competition_flow as f
from src import showcase45


class StudioTests(TestCase):
    def setUp(self):
        self.img = Image.new("RGB", (300, 200))
        self.studio = f.Studio(stage="matches", species="cat", photo=self.img, crop=10, source="upload",
                               choices=[dict(name="Maple", image=self.img, url="img", credit={}, score=.75,
                                             file="cat/cat04.jpg")])
        self.engine = self.enterContext(patch.object(f.search, "get_engine")).return_value
        self.engine.explain.return_value = dict(method="dinov2", items=[dict(score=.750001)])
        self.enterContext(patch.object(f.Studio, "_cooldown", return_value=0))
        self.enterContext(patch.object(f.gallery27, "card_credit", return_value=("a","b")))
        self.enterContext(patch.object(f.search, "status", return_value="ready"))
        self.enterContext(patch.object(f.Studio, "_limited", return_value=False))
        self.render = self.enterContext(patch.object(f, "render_print", return_value=b"Image1"))

    def do(self, action, **kwargs):
        self.assertTrue(self.studio.dispatch(dict(type=action, revision=self.studio.revision, **kwargs)))

    def test_cache_and_paths(self):
        self.do("explain", files=["ignore"])
        self.do("explain")
        args = self.engine.explain.call_args.args
        self.assertEqual(args[0].size, (240,160))
        self.assertEqual(args[1:], ("cat", ["cat/cat04.jpg"]))
        self.engine.explain.assert_called_once()
        view = self.studio.view()
        self.assertEqual(view["evidence"]["method"], "dinov2")
        self.assertNotIn("file", view["choices"][0])
        self.do("pick", index=0)
        self.assertNotIn("evidence", self.studio.view())
        self.do("choose")
        self.assertTrue(self.studio.view()["evidence"])
        self.do("edit")
        self.assertFalse(self.studio.evidence)

    def test_bad_or_busy_explanation_still_allows_a_print(self):
        self.engine.explain.return_value["items"][0]["score"] = .64
        self.do("explain")
        self.assertEqual(self.studio.error, "explanation")
        self.assertFalse(self.studio.evidence)
        self.engine.explain.side_effect = f.InferenceBusy
        self.do("explain")
        self.assertEqual(self.studio.error, "busy")
        self.do("pick", index=0)
        self.assertEqual(self.studio.stage, "card")

    def test_edits_and_reset(self):
        self.do("explain")
        self.do("pick", index=0)
        self.assertEqual(self.studio.view()["dimensions"], (3000,2160))
        self.do("style", name="Pixel", message="  Worlds   apart.  ", kind="poster", theme="night")
        self.assertEqual(self.studio.view()["message"], "Worlds apart.")
        self.assertEqual(self.studio.view()["dimensions"], (3000,4000))
        self.assertNotIn("Worlds", repr(self.studio))
        self.assertNotIn("Pixel", repr(self.studio))
        self.assertFalse(self.studio.dispatch(dict(type="style", revision=0, name="Late")))
        self.do("style", kind="wallpaper")
        self.assertEqual(self.render.call_args.args[2:], ("Pixel", "Maple", "night", "wallpaper","Worlds apart."))
        self.do("skip")
        self.assertEqual(self.studio.status, "skipped")
        self.assertEqual(self.studio.view()["dimensions"], (1440,3200))
        self.assertTrue(self.studio.card)
        self.do("reset")
        self.assertFalse(self.studio.card or self.studio.evidence or self.studio.photo or self.studio.choices)
        self.assertFalse(self.studio.dedication or self.studio.name)

    def test_bad_edits_never_replace_last_good_image(self):
        self.do("pick", index=0)
        for bad in (dict(kind="a"),dict(kind=[]),dict(message=None),dict(message="ab\ncd"),
                    dict(message="x"*49),dict(name="<script>"),dict(message="a\u202eb")):
            self.do("style", **bad)
            self.assertEqual(self.studio.error, "details")
        self.render.assert_called_once()
        self.render.side_effect = ValueError
        self.do("style", message="Try later")
        self.assertEqual(self.studio.error, "details")
        self.assertEqual(self.studio.card, b"Image1")
        self.assertEqual(self.studio.dedication, "")

    def test_studio_slot_and_credits(self):
        self.studio.source = "cat"
        slot = Mock()
        slot.acquire.return_value = False
        with patch.object(f, "_PRINT_SLOT", slot):
            self.do("pick", index=0)
            self.assertEqual(self.studio.error, "busy")
            self.render.assert_not_called()
            slot.release.assert_not_called()
            slot.acquire.return_value = True
            self.do("pick", index=0)
            slot.release.assert_called_once()
            self.assertEqual(len(self.render.call_args.kwargs["credits"]),2)
            self.assertEqual(self.render.call_args.args[0].size, (240,160))

    def test_missing_sample_is_not_a_startup_failure(self):
        with patch.object(showcase45.gallery27, "verified_bytes", side_effect=ValueError):
            self.assertEqual(showcase45.add_samples("original"), "original")
