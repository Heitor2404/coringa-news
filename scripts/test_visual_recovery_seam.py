import unittest
from PIL import Image
from scripts.visual_recovery_seam import harmonize,boundary_scores
from scripts.visual_recovery_contract import composite,protected_canvas

class SeamTests(unittest.TestCase):
    def test_horizontal_and_vertical_protected(self):
        for size in [(160,90),(90,220)]:
            orig=Image.new("RGB",size,(220,60,10))
            raw=Image.new("RGB",(432,768),(10,130,200))
            rect=protected_canvas(*size,*raw.size);x,y,w,h=rect
            before=raw.copy();before.paste(orig.resize((w,h),Image.Resampling.LANCZOS),(x,y))
            after=harmonize(before,rect)
            self.assertGreater(max(boundary_scores(before,rect)),80)
            self.assertEqual(max(boundary_scores(after,rect)),0)
            self.assertEqual(after.crop((x,y,x+w,y+h)).tobytes(),before.crop((x,y,x+w,y+h)).tobytes())
            self.assertEqual(after.getpixel((0,0)),before.getpixel((0,0)))
            self.assertEqual(composite(orig,raw).tobytes(),before.tobytes())
    def test_no_margin(self):
        im=Image.new("RGB",(9,16),"red")
        self.assertEqual(harmonize(im,(0,0,9,16)).tobytes(),im.tobytes())
    def test_matching_seam_unchanged(self):
        im=Image.new("RGB",(432,768),"green")
        self.assertEqual(harmonize(im,(0,262,432,243)).tobytes(),im.tobytes())
if __name__=="__main__":unittest.main()
