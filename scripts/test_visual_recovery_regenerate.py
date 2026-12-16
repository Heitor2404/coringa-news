import unittest
from PIL import Image
from scripts.visual_recovery_regenerate import seam_condition,seam_compose,seam_geometry

class TestGenerativeSeam(unittest.TestCase):
    def test_horizontal_seams_are_inside_mask_and_not_pasted(self):
        size=(432,768);rect=(0,262,432,243);im=Image.new("RGB",(432,243),(10,20,30))
        c,m,k,p=seam_condition(im,size,rect)
        self.assertEqual(k,(0,342,432,425))
        for y in (261,262,263,504,505,506):
            self.assertEqual(m.getpixel((200,y)),255)
            self.assertEqual(c.getpixel((200,y)),(0,0,0))
        raw=Image.new("RGB",size,(190,200,210))
        result,_,_=seam_compose(raw,im,rect)
        self.assertEqual(result.crop(p).tobytes(),im.crop((0,p[1]-262,432,p[3]-262)).tobytes())
        self.assertEqual(result.getpixel((200,262)),raw.getpixel((200,262)))
        self.assertEqual(result.getpixel((200,504)),raw.getpixel((200,504)))
    def test_side_expansion(self):
        size=(768,432);rect=(262,0,243,432);im=Image.new("RGB",(243,432),"red")
        c,m,k,p=seam_condition(im,size,rect)
        self.assertEqual(m.getpixel((262,200)),255)
        self.assertEqual(m.getpixel((504,200)),255)
        result,_,_=seam_compose(Image.new("RGB",size,"blue"),im,rect)
        self.assertEqual(result.getpixel((262,200)),(0,0,255))
        self.assertEqual(result.getpixel((383,200)),(255,0,0))
    def test_too_narrow_rejected(self):
        with self.assertRaises(ValueError):seam_geometry((432,768),(0,350,432,40))
    def test_notebook_is_really_patched(self):
        from scripts.submit_kaggle_vace_seam import make_notebook
        n=make_notebook()
        code="\n".join("".join(c["source"]) for c in n["cells"] if c["cell_type"]=="code")
        for snippet in ("seam_condition(im,(W,H)","seam_compose(frame,im","num_inference_steps=16","artistic-master.mp4","protected_pixels=False","coringa-vace-seam-03"):
            self.assertIn(snippet,code)
        self.assertNotIn("frame.paste(im,(0,y))",code)
        for c in n["cells"]:
            if c["cell_type"]=="code":compile("\n".join(x for x in "".join(c["source"]).splitlines() if not x.startswith("%")),"notebook","exec")
