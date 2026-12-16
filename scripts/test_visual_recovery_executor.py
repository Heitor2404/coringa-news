import tempfile
import unittest
from pathlib import Path
from PIL import Image
from scripts.visual_recovery_executor import command, run_model, prepare_png_frames, restore_png_frames, verify_weights, digest

class ExecutorTests(unittest.TestCase):
    def test_vace(self):
        a=command("wan-vace-1.3b","python",Path("/repo"),Path("/weights"),Path("/out/v.mp4"),"sky",49,"source.mp4","mask.mp4")
        self.assertIn("--src_mask",a);self.assertIn("vace-1.3B",a)
    def test_ti2v(self):
        a=command("wan-ti2v-5b","python",Path("/repo"),Path("/weights"),Path("/out/v.mp4"),"sky",49,"photo.png")
        self.assertIn("--image",a);self.assertNotIn("--src_mask",a)
    def test_no_authorization(self):
        with self.assertRaisesRegex(RuntimeError,"GPU_NOT_AUTHORIZED"):
            run_model("wan-vace-1.3b",{},"out.mp4","sky")
    def test_bad_count(self):
        with self.assertRaises(ValueError):
            command("wan-ti2v-5b","python",Path("/repo"),Path("/weights"),Path("/out/v.mp4"),"sky",48)
    def test_png_sequence(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/"src";src.mkdir();gen=root/"gen";gen.mkdir()
            for i in range(3):
                Image.new("RGB",(160,90),(i*40,20,30)).save(src/f"{i:05}.png")
                Image.new("RGB",(432,768),(20,30,200)).save(gen/f"{i:05}.png")
            self.assertEqual(prepare_png_frames(src,root/"prep"),3)
            res=restore_png_frames(src,gen,root/"out")
            self.assertEqual(res["frames"],3);self.assertFalse(res["coverage_credit"])
            with Image.open(root/"out/00002.png") as im:
                self.assertEqual(im.getpixel((216,384)),(80,20,30))
    def test_weights(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"weight";p.write_bytes(b"test")
            verify_weights(d,{"weight":digest(p)})
            with self.assertRaises(ValueError):verify_weights(d,{"weight":"0"*64})

if __name__=="__main__":unittest.main()
