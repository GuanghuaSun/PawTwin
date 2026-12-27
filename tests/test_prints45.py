"""Verify dimensions, both subjects, personalization and traveling printed attribution."""
from io import BytesIO
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw
from src import gallery27, prints45 as art


class Keepsakes(unittest.TestCase):
    def setUp(self):
        self.q=Image.new("RGB",(300,220),(0,26,240))
        self.m=Image.new("RGB",(200,250),(255,16,49))
        self.q.getexif()[270]="private-tag"
        self.q.info["exif"]=self.q.getexif().tobytes()
        self.rows=[("Left   Night sky / Alex","example.org    /    CC0"),
                   ("Right   An image / Cat","example.org    /    CC BY 4.0")]

    def test_formats_have_two_subjects_credits_and_no_source_metadata(self):
        for kind,theme in zip(("postcard","poster","wallpaper"),("forest","peach","night")):
            with self.subTest(kind=kind):
                with patch.object(art,"_typeset",wraps=art._typeset) as painted:
                    data=art.render_print(self.q,self.m,"Dot","Bean",theme,kind,"A good day.",credits=self.rows)
                result=Image.open(BytesIO(data))
                self.assertEqual(result.size,art.SIZES[kind])
                self.assertEqual(result.format,"JPEG")
                self.assertFalse(result.getexif())
                self.assertNotIn(b"private-tag",data)
                self.assertEqual(result.info["dpi"],(300,300))
                self.assertEqual(self.q.getexif()[270],"private-tag")
                sample=result.resize((120,140),Image.Resampling.NEAREST)
                pixels=list(sample.get_flattened_data() if hasattr(sample,"get_flattened_data") else sample.getdata())
                for color in ((0,26,240),(255,16,49)):
                    self.assertGreater(sum(all(abs(a-b)<5 for a,b in zip(pixel,color))
                                           for pixel in pixels),150)
                lines=" ".join(item.args[2] for item in painted.call_args_list)
                for text in ("A good day.","Night sky / Alex","An image / Cat","CC BY 4.0","CC0"):
                    self.assertIn(text,lines)
                self.assertIn("Right   " if kind=="postcard" else "Bottom   ",lines)

    def test_invalid_or_unrenderable_text_is_not_replaced(self):
        for value in ("*"*49,"one\nline","a\u202eb","x\0",None):
            with self.assertRaises(ValueError):
                art._caption(value,"fallback",48)
        self.assertEqual(art._caption("   ","You",16),"You")
        self.assertEqual(art._caption("  R\u00e9my   June  ","You",16),"Rémy June")
        with patch.object(art,"_east_asian_font",return_value=None),patch.object(art,"_supports",return_value=False):
            with self.assertRaises(ValueError):
                art._face("caption",36,"团团")

    def test_invalid_format_or_missing_license(self):
        for kind,theme in (("bad","forest"),("poster","bad")):
            with self.assertRaises(ValueError):
                art.render_print(self.q,self.m,"A","B",theme,kind,"",credits=self.rows)
        draw=ImageDraw.Draw(self.q)
        for credits in ([],self.rows*2,[(" ","text")]):
            with self.assertRaises(ValueError):
                art._credits(draw,1440,100,credits,"black",True)

    def test_portraits_and_landscapes_keep_their_edges(self):
        frame=Image.new("RGB",(720,720))
        im=Image.new("RGB",(320,160),"white")
        for marker,x,y in (("red",0,0),("blue",300,0),("green",0,140),("purple",300,140)):
            ImageDraw.Draw(im).rectangle((x,y,x+19,y+19),fill=marker)
        art._photo(frame,im,360,360,500,500,24,0,art.EDITION["peach"])
        self.assertEqual(frame.getpixel((125,250)),(255,0,0))
        self.assertEqual(frame.getpixel((595,250)),(0,0,255))
        self.assertEqual(frame.getpixel((125,470)),(0,128,0))
        self.assertEqual(frame.getpixel((595,470)),(128,0,128))

    def test_every_catalog_notice_fits(self):
        catalog=gallery27.catalog()
        self.assertGreaterEqual(len(catalog), 64)
        for width in (1440,3000):
            draw=ImageDraw.Draw(Image.new("RGB",(width,340)))
            # Measure the real text against the same boxes without rasterizing it 168 times.
            with patch.object(draw,"text") as text:
                for row in catalog.values():
                    art._credits(draw,width,160,[gallery27.card_credit("Right",row,True)],"black",width==1440)
                for call in text.call_args_list:
                    box=draw.textbbox(call.args[0],call.args[1],font=call.kwargs["font"])
                    self.assertGreaterEqual(box[0],36)
                    self.assertLessEqual(box[2],width-36)
                    self.assertGreaterEqual(box[1],0)
                    self.assertLessEqual(box[3],340)
