"""Release checks for bounded rendering and the station's optional image modules."""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from io import BytesIO
import sys
from threading import get_ident
import unittest
from unittest.mock import patch

from PIL import Image

from src import competition_card as fonts, competition_flow as flow, serve55
from src.retrieval import read_upload


class ReleaseChecks(unittest.TestCase):
    def test_station_denies_optional_evaluators_and_reads_uploads(self):
        images=[]
        for fmt in ("PNG","JPEG"):
            buf=BytesIO()
            Image.new("RGB",(288,300),"teal").save(buf,format=fmt)
            images.append(buf.getvalue())
        with patch.dict(sys.modules):
            serve55.restrict_image_math()
            for name in ("PIL.ImageMath","PIL._imagingmath"):
                with self.assertRaises(ModuleNotFoundError):
                    import_module(name)
            for src in images:
                self.assertEqual(read_upload(src).size,(288,300))

    def test_reject_preloaded_module(self):
        with patch.dict(sys.modules,{"PIL.ImageMath":object()}):
            with self.assertRaises(RuntimeError):
                serve55.restrict_image_math()

    def test_primes_two_real_threads_without_a_delivery(self):
        seen=set()
        def render(left,right,*args,**kwargs):
            self.assertEqual(left.size,(96,96))
            self.assertIs(left,right)
            seen.add(get_ident())
            return b"\xff\xd8test"
        with ThreadPoolExecutor(max_workers=2) as pool, patch.object(flow,"_RENDERER",pool), \
             patch.object(flow,"render_print",side_effect=render):
            flow.warm_prints()
        self.assertEqual(len(seen),2)

    def test_no_readiness_after_bad_initialization(self):
        with ThreadPoolExecutor(max_workers=2) as pool, patch.object(flow,"_RENDERER",pool), \
             patch.object(flow,"render_print",return_value=b""):
            with self.assertRaisesRegex(RuntimeError,"Print engine"):
                flow.warm_prints()

    def test_distinct_font_faces_for_each_draw(self):
        one,two=fonts._font("brand",40),fonts._font("brand",40)
        self.assertIsNot(one,two)
        self.assertEqual(one.getbbox("Maple"),two.getbbox("Maple"))
        self.assertLessEqual(fonts._font_bytes.cache_info().maxsize,5)
