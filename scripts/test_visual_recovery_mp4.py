import tempfile,unittest
from pathlib import Path
from scripts.visual_recovery_mp4 import ff,prepare,finalize,probe,FINAL,FPS

class MP4RecoveryTests(unittest.TestCase):
    def test_lossless_roundtrip_not_ai(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/"source.mp4";generated=root/"fixture.mp4"
            ff("-f","lavfi","-i","testsrc2=size=160x90:rate=16","-frames:v",9,"-c:v","libx264","-threads",2,source)
            ff("-f","lavfi","-i","color=c=blue:s=432x768:r=16","-frames:v",9,"-c:v","libx264","-threads",2,generated)
            meta=prepare(source,root/"work",9)
            out=root/"output.mp4"
            result=finalize(root/"work",generated,out,9)
            self.assertEqual(probe(out),(*FINAL,FPS,9))
            self.assertTrue(result["lossless_pixel_roundtrip"])
            self.assertFalse(result["coverage_credit"])
            self.assertEqual(meta["frames"],9)
    def test_wrong_timeline(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);g=root/"fixture.mp4"
            ff("-f","lavfi","-i","color=c=blue:s=432x768:r=16","-frames:v",5,"-c:v","libx264","-threads",2,g)
            with self.assertRaises(ValueError):finalize(root,g,root/"out.mp4",9)
if __name__=="__main__":unittest.main()
