"""Check that only the four occlusions enter compact inference."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest import TestCase

import numpy as np
from PIL import Image

from src.explain45 import _measure
from src.inference29 import measuring_probes, probe_batch


class ProbeContextTests(TestCase):
    def test_four_probes_only(self):
        calls = []
        def single(image):
            calls.append((1, measuring_probes()))
            return np.ones(384, dtype=np.float32)
        def batch(images):
            calls.append((len(images), measuring_probes()))
            return np.ones((4, 384), dtype=np.float32)
        def preview(image):
            self.assertFalse(measuring_probes())
            return "preview"
        encoder = SimpleNamespace(encode=single, batch=batch)
        with Image.new("RGB", (300, 260), "gray") as photo:
            for baseline in (True, False):
                _measure(photo, encoder, preview, need_baseline=baseline)
        self.assertEqual(calls, [(1, False), (4, True), (4, True)])
        self.assertFalse(measuring_probes())

    def test_nested_and_other_workers(self):
        with ThreadPoolExecutor(1) as pool, probe_batch():
            with probe_batch():
                self.assertTrue(measuring_probes())
                self.assertFalse(pool.submit(measuring_probes).result())
            self.assertTrue(measuring_probes())
        self.assertFalse(measuring_probes())

    def test_failure_does_not_change_next_request(self):
        def fail(images):
            self.assertTrue(measuring_probes())
            raise RuntimeError("interrupted")
        with Image.new("RGB", (256, 256)) as photo, ThreadPoolExecutor(1) as pool:
            result = pool.submit(_measure, photo, SimpleNamespace(batch=fail), None, need_baseline=False)
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                result.result()
            self.assertFalse(pool.submit(measuring_probes).result())
