"""Check public test fixtures and HTTP score rounding without any model or photos."""
import json
from pathlib import Path
import unittest

from scripts.verify_app41 import compare


class ReferenceTests(unittest.TestCase):
    def test_expected_coverage(self):
        ref = json.loads(Path(__file__).with_name("reference41.json").read_bytes())
        self.assertEqual(sum(k.startswith("test/") for k in ref), 20)
        self.assertEqual(sum(k.startswith("queries/") for k in ref), 4)
        for path, methods in ref.items():
            self.assertEqual(set(methods), {"dinov2","hsv"})
            for matches in methods.values():
                self.assertEqual(len({p for p,_ in matches}),3)
                self.assertEqual(len(matches),3)
                self.assertTrue(all(p.startswith("gallery/" + Path(path).stem[:3] + "/")
                                    and -1 <= score <= 1 for p,score in matches))

    def test_rank_swaps_and_excess_score_drift(self):
        ref = [["a", .91111], ["b", .72121], ["c", .62229]]
        catalog = {k: {"page_id":n} for n,(k,_) in enumerate(ref)}
        view = {"choices":[{"score":round(s, 4)} for _,s in ref], "credits":list(catalog.values())}
        self.assertEqual(len(compare(view, ref, catalog)), 3)
        with self.assertRaisesRegex(RuntimeError, "attribution"):
            compare(view, ref[::-1], catalog)
        view["choices"][0]["score"] += .001
        with self.assertRaisesRegex(RuntimeError, "score"):
            compare(view, ref, catalog)
