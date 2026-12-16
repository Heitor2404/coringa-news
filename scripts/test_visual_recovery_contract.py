import unittest
from PIL import Image
from scripts.visual_recovery_contract import *

class VisualRecoveryTests(unittest.TestCase):
    def test_horizontal(self):
        self.assertEqual(protected_canvas(1920,1080),(0,437,720,405))
    def test_mask_and_protection(self):
        a=Image.new("RGB",(160,90),(200,20,30))
        canvas,mask=prepare_frame(a,(160,288))
        self.assertEqual(mask.getpixel((0,0)),255)
        self.assertEqual(mask.getpixel((80,144)),0)
        b=Image.new("RGB",(160,288),(20,30,200))
        out=composite(a,b)
        self.assertEqual(out.getpixel((80,144)),(200,20,30))
        self.assertEqual(out.getpixel((0,0)),(20,30,200))
    def test_factual(self):
        self.assertEqual(plan(source_kind="video",crop_safe=False,factual_integral=True,illustration_allowed=True,available={"video_outpaint":["wan"]}).operation,"integral_or_replace")
    def test_no_gpu(self):
        self.assertEqual(verified_availability({}),{})
        self.assertEqual(plan(source_kind="missing",crop_safe=False,factual_integral=False,illustration_allowed=True,available={}).operation,"replace_or_factual_diagram")
    def test_sequence(self):
        with self.assertRaises(ValueError):
            list(composite_sequence([Image.new("RGB",(2,2))],[]))
    def test_provider(self):
        a=verified_availability({"wan-vace-1.3b":{"authorized":True,"smoke_passed":True,"local":True,"cost_usd":0}})
        self.assertEqual(a,{"video_outpaint":["wan-vace-1.3b"]})
        self.assertFalse(plan(source_kind="video",crop_safe=False,factual_integral=False,illustration_allowed=True,available=a).evidence_credit)

if __name__=="__main__":
    unittest.main()
