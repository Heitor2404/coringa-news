import unittest
import numpy as np
from PIL import Image
from scripts.visual_recovery_overlap import blend_overlap,stripe_metric

class OverlapTests(unittest.TestCase):
    def test_transition_core_and_exterior(self):
        raw=Image.new("RGB",(432,768),(50,100,160))
        src=Image.new("RGB",(432,244),(190,90,20))
        rect=(0,262,432,244)
        old=raw.copy();old.paste(src,(0,262))
        out,core,band=blend_overlap(src,raw,rect)
        self.assertGreater(band,40)
        self.assertEqual(out.getpixel((200,262)),raw.getpixel((200,262)))
        self.assertEqual(out.getpixel((200,261)),raw.getpixel((200,261)))
        self.assertEqual(out.getpixel((200,384)),src.getpixel((200,122)))
        self.assertEqual(out.crop((0,0,432,262)).tobytes(),raw.crop((0,0,432,262)).tobytes())
        self.assertLess(max(x["max"] for x in stripe_metric(out,rect)),max(x["max"] for x in stripe_metric(old,rect))/5)
        self.assertEqual(core,(0,262+band,432,244-2*band))
    def test_side_overlap(self):
        raw=Image.new("RGB",(432,768),(10,60,90))
        src=Image.new("RGB",(220,768),(90,130,50))
        out,core,band=blend_overlap(src,raw,(106,0,220,768))
        self.assertEqual(out.getpixel((106,400)),raw.getpixel((106,400)))
        self.assertEqual(out.getpixel((216,400)),src.getpixel((110,400)))
    def test_identical_texture(self):
        a=np.random.default_rng(42).integers(0,256,(768,432,3),dtype=np.uint8)
        raw=Image.fromarray(a)
        src=raw.crop((0,262,432,506))
        out,_,_=blend_overlap(src,raw,(0,262,432,244))
        self.assertEqual(out.tobytes(),raw.tobytes())

if __name__=="__main__":unittest.main()
