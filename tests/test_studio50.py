"""RC8 regression checks for framing, payload reuse and print defaults."""
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src import competition_flow as flow
from src import framing, gallery27, prints45, retrieval, studio_ui


class Framing(TestCase):
    def test_rectangular_default_preserves_legacy_pixels(self):
        photo = Image.new("RGB", (321, 217))
        self.assertIs(flow._crop(photo, 0), photo)
        self.assertEqual(framing.selection_box(photo.size, 10), (32, 21, 289, 196))
        self.assertEqual(flow._crop(photo, 30).size, (129, 87))

    def test_edges_and_odd_dimensions_stay_in_bounds(self):
        for size in ((1920, 320), (64, 377), (301, 153), (111, 472), (641, 641)):
            for n in (0, 1, 11, 29, 30):
                for x in (0, 1, 499, 500, 721, 999, 1000):
                    for y in (0, 500, 1000):
                        l, t, r, b = framing.selection_box(size, n, [x, y])
                        self.assertTrue(0 <= l < r <= size[0] and 0 <= t < b <= size[1])
                        self.assertEqual(r-l, b-t)
                        self.assertEqual(r-l, min(size)-2*(min(size)*n//100))

    def test_reject_client_coordinates_in_other_units(self):
        for point in (1, "0", True, [-1, 1], [1001, 0], [False, 7], [0.1, 0.1],
                      {}, [1], [[2], 3], [100, 200, 400], [1, float("nan")]):
            with self.assertRaises(ValueError):
                framing.selection_box((120, 60), 0, point)
        for scale in (True, 3.5, 31, -1):
            with self.assertRaises(ValueError):
                framing.selection_box((120, 60), scale)

    def test_keyboard_and_pointer_geometry_examples(self):
        self.assertEqual(framing.selection_box((960, 480), 0, [250, 500]), (0, 0, 480, 480))
        self.assertEqual(framing.selection_box((960, 480), 0, [750, 500]), (480, 0, 960, 480))
        self.assertEqual(framing.selection_box((321, 217), 10, [1000, 0]), (146, 0, 321, 175))

    def test_framing_keeps_original_and_crop_out_of_recommendations(self):
        original = Image.new("RGB", (220, 101), "red")
        crop = flow._crop(original, 0, [0, 0])
        unit = retrieval.HSV.encode(crop)
        idx = retrieval.GalleryIndex("cat", retrieval.HSV,
            [("a", "a", retrieval.pixel_hash(original), unit),
             ("b", "b", retrieval.pixel_hash(crop), unit), ("c", "c", "other", unit)], [])
        ranked = retrieval.SearchService(idx).search(crop, original_hash=retrieval.pixel_hash(original))
        self.assertEqual([r["pet_id"] for r in ranked["matches"]], ["c"])

    def test_two_supported_paths_only(self):
        self.assertIs(retrieval.load_encoder("hsv"), retrieval.HSV)
        for unknown in ("clip", "pca", "mobilenet", "", "manual"):
            with self.assertRaises(ValueError):
                retrieval.load_encoder(unknown)

    def test_bad_focus_cannot_fetch_a_model(self):
        s = flow.Studio(stage="edit", photo=Image.new("RGB", (96, 96)))
        with patch.object(flow.search, "start_warmup") as model:
            s.dispatch(dict(revision=0, type="search", species="dog", crop=0, focus=[12, True]))
        model.assert_not_called()
        self.assertEqual((s.error, s.stage, s.focus), ("input", "edit", None))


class PrintContinuity(TestCase):
    def setUp(self):
        photo = Image.new("RGB", (480, 240), "red")
        photo.paste("navy", (240, 0, 480, 240))
        self.studio = flow.Studio(stage="matches", species="cat", photo=photo, focus=(750, 500),
                                  source="upload", choices=[dict(name="Maple", image=photo, url="image",
                                                               credit={}, score=.75, file="cat/cat04.jpg")])
        self.enterContext(patch.object(flow.Studio, "_limited", return_value=False))
        self.enterContext(patch.object(flow.Studio, "_cooldown", return_value=0))
        self.enterContext(patch.object(flow.gallery27, "card_credit", return_value=("A", "B")))
        self.enterContext(patch.object(flow.search, "status", return_value="ready"))
        self.render = self.enterContext(patch.object(flow, "render_print", return_value=b"first"))

    def act(self, action, **data):
        self.assertTrue(self.studio.dispatch(dict(revision=self.studio.revision, type=action, **data)))

    def test_explanation_avatar_and_artwork_share_selection(self):
        engine = self.enterContext(patch.object(flow.search, "get_engine")).return_value
        engine.explain.return_value = dict(method="dinov2", items=[dict(score=.75)])
        self.act("explain")
        crop = engine.explain.call_args.args[0]
        self.assertEqual(crop.size, (240, 240))
        self.assertEqual(crop.getpixel((0, 0)), (0, 0, 128))
        with patch.object(studio_ui, "preview") as avatar:
            studio_ui.payload(self.studio)
        self.assertEqual(avatar.call_args.args[0].size, (144, 144))
        self.act("pick", index=0)
        self.assertEqual(self.render.call_args.args[0].tobytes(), crop.tobytes())
        self.act("reset")
        self.assertIsNone(self.studio.focus)
        self.assertIsNone(self.studio.photo)

    def test_delivery_skips_unchanged_jpeg_only_with_exact_positive_revision(self):
        self.act("pick", index=0)
        result = studio_ui.payload(self.studio)
        rev = result["printRevision"]
        for wrong in (None, 0, rev+1, str(rev), float(rev), True):
            self.assertEqual(result["card"], studio_ui.payload(self.studio, known_print=wrong)["card"])
        self.act("support")
        self.assertIsNone(studio_ui.payload(self.studio, known_print=rev)["card"])
        self.assertTrue(self.studio.view()["card"])
        self.act("card")
        self.render.return_value = b"second"
        self.act("style", kind="poster")
        changed = studio_ui.payload(self.studio, known_print=rev)
        self.assertNotEqual(changed["printRevision"], rev)
        self.assertNotEqual(changed["card"], result["card"])

    def test_example_name_is_editable_and_can_be_cleared(self):
        for name in gallery27.SAMPLES:
            s = flow.Studio()
            s.dispatch(dict(revision=0, type="receive", sample=name))
            self.assertEqual(s.name, flow.SAMPLE_NAMES[name])
            self.assertEqual(s.stage, "edit")
            s.dispatch(dict(revision=1, type="reset"))
            self.assertEqual(s.name, "")
        self.studio.name = "Milo"
        self.act("pick", index=0, lang="en")
        self.act("style", name="")
        self.assertEqual(self.studio.name, "")
        self.assertEqual(self.studio.view()["defaultMessage"], prints45.DEFAULT_MESSAGE)

    def test_localized_defaults_follow_the_actual_render(self):
        self.act("pick", index=0, lang="zh")
        self.assertEqual(self.render.call_args.kwargs["language"], "zh")
        self.assertEqual(self.studio.view()["defaultMessage"], prints45.DEFAULT_ZH)
        self.render.side_effect = ValueError("unsupported glyph")
        self.act("style", name="Dot", lang="en")
        self.assertEqual(self.studio.view()["printLanguage"], "zh")
        self.assertEqual(self.studio.view()["defaultMessage"], prints45.DEFAULT_ZH)


class Upload(TestCase):
    def test_hidden_pixels_and_exif_do_not_travel(self):
        photo = Image.new("RGBA", (80, 80), (255, 0, 0, 0))
        photo.paste((0, 128, 0, 255), (40, 0, 80, 80))
        photo.getexif()[270] = "location-sentinel"
        file = BytesIO()
        photo.save(file, "PNG", exif=photo.getexif())
        cleaned = retrieval.read_upload(file.getvalue())
        self.assertEqual(cleaned.getpixel((0, 0)), (255, 255, 255))
        self.assertFalse(cleaned.getexif())
        self.assertFalse(cleaned.info)

    def test_rotation_precedes_the_framing_coordinates(self):
        image = Image.new("RGB", (238, 128), "green")
        image.getexif()[274] = 6
        file = BytesIO()
        image.save(file, "JPEG", exif=image.getexif())
        cleaned = retrieval.read_upload(file.getvalue())
        self.assertEqual(cleaned.size, (128, 238))
        self.assertFalse(cleaned.getexif())

    def test_blank_and_animated_uploads_are_rejected(self):
        import base64
        first = Image.new("RGB", (160, 100), "green")
        second = Image.new("RGB", first.size, "blue")
        for rest in ([], [second]):
            file = BytesIO()
            first.save(file, "PNG", save_all=bool(rest), append_images=rest)
            with self.assertRaises(ValueError):
                flow._upload(base64.b64encode(file.getvalue()).decode("ascii"))
