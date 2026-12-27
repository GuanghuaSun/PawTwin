"""Check signed occlusion effects and HSV explanations without any private images."""
import json
from types import SimpleNamespace
import unittest

import numpy as np
from PIL import Image

from src import competition_search as search, explain45 as ex
from src.inference29 import InferenceBusy, InferenceGate
from src.retrieval import HSV


def unit(x):
    vector = np.zeros(384, dtype=np.float32)
    vector[0], vector[1] = x, np.sqrt(1-x*x)
    return vector


class ExplanationTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (256, 256), "white")
        self.image.paste("black", (16, 16, 128, 128))
        self.palette = HSV.encode(self.image)

    def test_palette_share_is_a_product_share(self):
        query = np.zeros(192)
        target = np.zeros(192)
        query[[0, 3]] = [0.8, 0.6]
        target[[0, 3]] = [0.6, 0.8]
        score, items = ex._colors(query, target)
        self.assertAlmostEqual(score, .96)
        self.assertEqual([v["share"] for v in items], [.5, .5])
        self.assertEqual(items[0]["hex"], "#202020")
        self.assertEqual(items[1]["hex"], "#e0e0e0")
        target[0] = target[3] = 0
        target[1] = 1
        self.assertEqual(ex._colors(query, target), (0.0, []))

    def test_only_three_positive_contributions_and_no_rounding_up_to_full_score(self):
        sample = np.zeros(192)
        sample[[0, 1, 2, 3]] = .5
        score, items = ex._colors(sample, sample)
        self.assertEqual(score, 1)
        self.assertEqual(len(items), 3)
        self.assertEqual(sum(v["share"] for v in items), .75)
        sample[1] = np.nan
        with self.assertRaises(ValueError):
            ex._colors(sample, sample)

    def test_one_batch_shared_across_three_targets(self):
        calls = []
        def batch(probes):
            calls.append(len(probes))
            for i, p in enumerate(probes):
                pixels = np.asarray(p)
                y, x = divmod(i, 2)
                mask = np.zeros((256, 256), dtype=bool)
                mask[16+112*y:128+112*y, 16+112*x:128+112*x] = True
                np.testing.assert_array_equal(pixels[~mask], np.asarray(self.image)[~mask])
                self.assertTrue((pixels[mask] == 191).all())
            return np.stack([unit(x) for x in (.25, .5, .75, 0)])
        encoder = SimpleNamespace(encode=lambda _: unit(.5), batch=batch)
        pairs = [(unit(1), self.palette), (-unit(1), self.palette), (unit(0), self.palette)]
        before = self.image.tobytes()
        proof = ex.evidence(self.image, "dinov2", encoder, pairs, lambda im: list(im.size))
        json.dumps(proof, allow_nan=False)
        self.assertEqual(calls, [4])
        self.assertEqual(proof["preview"], [224, 224])
        self.assertEqual(proof["items"][0]["drops"], [.25, 0, -.25, .5])
        self.assertEqual(proof["items"][0]["strongest"], 3)
        self.assertEqual(proof["items"][1]["strongest"], 2)
        self.assertEqual(proof["items"][1]["score"], -.5)
        self.assertEqual(self.image.tobytes(), before)

    def test_no_false_winner_on_increases_ties_and_noise(self):
        for drops in ((-.2, -.1, -.1, -.3), (0, 0, 0, 0), (0, .12, .12, -.1), (.0009, 0, -.1, 0),
                      (.1, .0991, -.03, -.2)):
            self.assertIsNone(ex._strongest(drops))
        self.assertEqual(ex._strongest((.11, .05, .06, .04)), 0)

    def test_dino_square_matches_actual_preprocessing(self):
        from src.dino_cpu import pixels
        from src.vit import PREPROCESS
        spec = PREPROCESS["dinov2"]
        rng = np.random.default_rng(121)
        for h, w in ((590, 307), (287, 594), (512, 512), (65, 104)):
            photo = Image.fromarray(rng.integers(0, 256, (h, w, 3), dtype=np.uint8))
            with ex._input_square(photo) as cropped:
                self.assertEqual(cropped.size, (256,256))
                np.testing.assert_array_equal(pixels(cropped, spec), pixels(photo, spec))

    def engine(self):
        model = search._Engine.__new__(search._Engine)
        model.method = "hsv"
        model._retired = False
        model._lock = InferenceGate(slots=1, pending=0)
        model._portraits = {"cat/a.jpg": SimpleNamespace(hsv=self.palette)}
        index = SimpleNamespace(entries=[("cat/a.jpg", "a", "hash", self.palette)], encoder=HSV)
        model._services = {"cat": SimpleNamespace(index=index)}
        return model

    def test_hsv_preserves_preview_frame_and_skips_occlusion(self):
        engine = self.engine()
        proof = engine.explain(self.image, "cat", ["cat/a.jpg"])
        self.assertTrue(proof["preview"].startswith("data:image/jpeg;base64,"))
        item, = proof["items"]
        self.assertEqual(item["score"], 1)
        self.assertEqual(item["color_score"], 1)
        self.assertEqual(item["drops"], [])
        self.assertIsNone(item["strongest"])
        json.dumps(proof, allow_nan=False)
        with Image.new("RGB", (209, 87), "red") as rect:
            val = ex.evidence(rect, "hsv", HSV, [(self.palette, self.palette)], lambda p: p.size)
            self.assertEqual(val["preview"], (169, 71))

    def test_reject_unknown_or_duplicate_files(self):
        engine = self.engine()
        for names in ([], ["cat/a.jpg"]*2, ["a","b","c","d"], [None], "cat/a.jpg"):
            with self.assertRaises(ValueError):
                engine.explain(self.image, "cat", names)
        with self.assertRaises(search.GalleryUnavailable):
            engine.explain(self.image, "cat", ["dog/a.jpg"])

    def test_busy_gate_retirement_and_recovery(self):
        engine = self.engine()
        with engine._lock, self.assertRaises(InferenceBusy):
            engine.explain(self.image, "cat", ["cat/a.jpg"])
        self.assertEqual(engine.explain(self.image, "cat", ["cat/a.jpg"])["method"], "hsv")
        engine._retired = True
        with self.assertRaises(search.GalleryUnavailable):
            engine.explain(self.image, "cat", ["cat/a.jpg"])

    def test_bad_model_output_is_not_used_or_cached(self):
        engine = self.engine()
        engine._portraits["cat/a.jpg"].hsv = np.full(192, np.nan)
        with self.assertRaises(search.ModelUnavailable):
            engine.explain(self.image, "cat", ["cat/a.jpg"])
        self.assertFalse(engine._retired)
        engine._portraits["cat/a.jpg"].hsv = self.palette
        self.assertEqual(engine.explain(self.image, "cat", ["cat/a.jpg"])["method"], "hsv")
