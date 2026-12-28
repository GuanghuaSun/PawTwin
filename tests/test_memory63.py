"""Offline memory ownership, image fidelity and bounded renderer regression checks."""
from threading import BoundedSemaphore, Event
from time import monotonic
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PIL import Image

from src import prints45 as art, print_schedule62 as pool


class DecliningProfile(dict):
    def __setitem__(self, key, value):
        if key == "overtakes":
            raise MemoryError()
        super().__setitem__(key,value)


class PermitTests(TestCase):
    def run_job(self, call, expected, profile=None):
        slots=BoundedSemaphore(1)
        self.assertTrue(slots.acquire(False))
        job=SimpleNamespace(kind="poster",queued=monotonic(),discarded=Event(),profile=profile)
        workers=pool.PrintPool()
        try:
            result=workers.submit(call,job,slots)
            self.assertEqual(result.result(timeout=6),expected)
        finally:
            workers.shutdown()
        self.assertEqual(workers.posters,0)
        self.assertFalse(workers.pending)
        self.assertTrue(slots.acquire(False))
        self.assertFalse(slots.acquire(False))
        slots.release()

    def test_failed_before_renderer_cleanup(self):
        def fail(job,permit):
            raise MemoryError()
        self.run_job(fail, ("print_failed",None))

    def test_failed_after_renderer_cleanup(self):
        def fail(job,permit):
            permit.release()
            raise MemoryError()
        self.run_job(fail, ("print_failed",None))

    def test_missing_diagnostic_never_strands_job(self):
        def finish(job,permit):
            permit.release()
            return "ok"
        self.run_job(finish,"ok",DecliningProfile())

    def test_normal_return_reclaims_permit_without_double_release(self):
        self.run_job(lambda job,permit: 12,12)


class LayerLife(TestCase):
    def setUp(self):
        self.left=Image.new("RGB",(64,80),"green")
        self.right=Image.new("RGB",(64,80),"red")
        self.canvas=Image.new("RGB",(200,200))
        self.spec=(64,80,3,3,art.EDITION["forest"],False)
        for im in (self.left,self.right,self.canvas):
            self.addCleanup(im.close)

    def test_retained_pixel_limit(self):
        self.assertEqual(art._PLATE_LIMIT,56*1024**2)

    def test_private_layer_closed_even_if_paste_fails(self):
        layer=Image.new("RGBA",(50,50))
        with patch.object(art,"_make_layer",return_value=layer), \
             patch.object(self.canvas,"paste",side_effect=MemoryError), self.assertRaises(MemoryError):
            art._photo(self.canvas,self.left,100,100,*self.spec)
        with self.assertRaises(ValueError):
            layer.getpixel((0,0))
        self.assertEqual(self.left.getpixel((0,0)),(0,128,0))

    def test_shared_layer_not_closed_by_one_failed_request(self):
        self.right._pawtwin_reference=object()
        layer=Image.new("RGBA",(50,50),"blue")
        self.addCleanup(layer.close)
        with patch.object(art,"_reference_plate",return_value=layer):
            with patch.object(self.canvas,"paste",side_effect=MemoryError), self.assertRaises(MemoryError):
                art._photo(self.canvas,self.right,100,100,*self.spec,right=True)
            art._photo(self.canvas,self.right,100,100,*self.spec,right=True)
        self.assertEqual(self.canvas.getpixel((100,100)),(0,0,255))

    def test_close_failed_canvas_with_retained_traceback(self):
        held = []
        def fail(out,*args):
            held.append(out)
            raise MemoryError()
        with patch.object(art,"_poster",fail), patch.dict(art.SIZES,poster=(90,120)):
            try:
                art.render_print(self.left,self.right,"Leo","Milo","forest","poster","Hi",credits=[])
            except MemoryError as exc:
                self.assertIsNotNone(exc.__traceback__)
                with self.assertRaises(ValueError):
                    held[0].getpixel((0,0))
            else:
                self.fail("Expected failure")
        self.assertEqual(self.left.getpixel((0,0)),(0,128,0))

    def test_internal_resize_does_not_close_original(self):
        before=self.left.tobytes()
        layer=art._make_layer(self.left,*self.spec)
        layer.close()
        self.assertEqual(self.left.tobytes(),before)


class ModelMemory(TestCase):
    def test_batch_buffer_and_pooling_are_compact(self):
        import torch
        from src import dino_cpu
        from src.vit import PREPROCESS
        # Expanded zero views avoid any file access or extra checkpoint-sized copy.
        spec=PREPROCESS["dinov2"]
        state={k:torch.zeros(1).expand(size) for k,size in dino_cpu._shapes().items()}
        forward,transform=dino_cpu.build(state,spec)
        with Image.new("RGB",(310,252),"green") as a, Image.new("RGB",(252,310),"red") as b:
            t=transform(images=[a,b],return_tensors="pt",input_data_format="channels_last")
            self.assertTrue(t.pixel_values.is_contiguous())
            self.assertEqual(tuple(t.pixel_values.shape),(2,3,224,224))
            np.testing.assert_array_equal(t.pixel_values.numpy(), np.stack([dino_cpu.pixels(im,spec) for im in (a,b)]))
        before=t.pixel_values.clone()
        with torch.inference_mode():
            out=forward(pixel_values=t.pixel_values).pooler_output
            self.assertTrue(out.is_contiguous())
            self.assertEqual(tuple(out.shape),(2,384))
            self.assertEqual(out.untyped_storage().nbytes(),out.numel()*out.element_size())
            self.assertTrue(torch.equal(t.pixel_values,before))
