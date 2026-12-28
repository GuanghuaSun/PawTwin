"""Check exact score reuse, invalidation and privacy without loading a checkpoint."""
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PIL import Image

from src import competition_search as search, explain45, retrieval
from src.competition_flow import Studio
from src.inference29 import InferenceGate


class ReuseTests(TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (301, 230), "white")
        self.image.paste("black", (13, 8, 112, 105))
        self.calls = []

        def vector(value):
            v = np.zeros(384, dtype=np.float32)
            v[0:2] = (value, np.sqrt(1-value*value))
            return v

        def single(_):
            self.calls.append(1)
            return vector(.71234546)

        def batch(probes):
            self.calls.append(len(probes))
            return np.stack([vector(x) for x in (.71234469, .2249108, .19992, -.12)])

        encoder = retrieval.Encoder("DINO", "dinov2", single, batch)
        entries = [(f"cat/cat0{i}.jpg", f"cat0{i}", str(i), vector(v))
                   for i, v in enumerate((1, .34, -.25), 1)]
        index = retrieval.GalleryIndex("cat", encoder, entries, [])
        model = self.engine = search._Engine.__new__(search._Engine)
        model._lock, model._retired = InferenceGate(), False
        model.method, model._generation_key = "dinov2", object()
        model._services = {"cat": retrieval.SearchService(index)}
        palette = retrieval.HSV.encode(self.image)
        model._portraits = {row[0]: SimpleNamespace(hsv=palette) for row in entries}
        result = model.search(self.image, "cat")
        self.baseline = result["_baseline"]
        self.files = [r["file"] for r in result["matches"]]
        self.assertNotEqual(self.baseline.scores, tuple(r["score"] for r in result["matches"]))

    def test_same_output_without_reencoding(self):
        old = self.engine.explain(self.image, "cat", self.files)
        new = self.engine.explain(self.image, "cat", self.files, baseline=self.baseline)
        self.assertEqual(old, new)
        self.assertEqual(self.calls, [1, 1, 4, 4])

    def test_pixels_order_and_model_change_fall_back(self):
        for photo, paths in ((self.image.crop((0,0,240,220)), self.files),
                             (self.image, self.files[::-1]), (self.image, self.files[:2])):
            self.engine.explain(photo, "cat", paths, baseline=self.baseline)
        self.engine._generation_key = object()
        self.engine.explain(self.image, "cat", self.files, baseline=self.baseline)
        self.assertEqual(self.calls, [1] + [1, 4]*4)

    def test_invalid_values_cannot_drive_the_explanation(self):
        for bad in ((), (float('nan'),), (1.1,)):
            with self.assertRaises(ValueError):
                explain45.evidence(self.image, "dinov2", None, [(None, None)], None, baseline_scores=bad)
        self.assertEqual(self.calls, [1])

    def test_private_until_explain_or_edit_or_reset(self):
        studio = Studio(stage="edit", source="upload", photo=self.image)
        with (patch.object(search, "start_warmup", return_value="ready"),
              patch.object(search, "get_engine", return_value=self.engine),
              patch.object(search, "candidates", return_value=[(self.image,"url")]*3),
              patch.object(search, "verified_credits", return_value=[{}]*3),
              patch.object(Studio, "_limited", return_value=False)):
            for action in ("edit", "explain", "reset"):
                if studio.stage == "matches":
                    studio.dispatch(dict(type="edit", revision=studio.revision))
                studio.dispatch(dict(type="search", revision=studio.revision, species="cat", crop=0))
                self.assertEqual(studio._baseline, self.baseline)
                other = Studio()
                self.assertIsNone(other._baseline)
                self.assertNotIn(self.baseline.digest, repr(studio))
                self.assertNotIn(self.baseline.digest, json.dumps(studio.view()))
                self.assertNotIn("_baseline", json.dumps(studio.view()))
                studio.dispatch(dict(type=action, revision=studio.revision, baseline=[0,0,0]))
                self.assertIsNone(studio._baseline)
                if action == "explain":
                    self.assertEqual(len(studio.evidence["items"]), 3)
                    self.assertEqual(self.calls[-2:], [1, 4])
