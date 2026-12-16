import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from scripts.visual_recovery_mp4 import ff
from scripts.e412_freefield_film import exact_duration
from scripts.visual_recovery_executor import run_model
class T(unittest.TestCase):
    def test_timing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/"src.mp4";raw=p/"raw.mp4";dest=p/"out.mp4"
            ff("-f","lavfi","-i","testsrc2=s=160x90:r=8","-frames:v",8,"-c:v","libx264","-threads",2,src)
            ff("-f","lavfi","-i","testsrc2=s=160x90:r=16","-frames:v",15,"-c:v","libx264","-threads",2,raw)
            row=exact_duration(src,raw,dest)
            self.assertEqual(row["output"]["frames"],16);self.assertEqual(row["output"]["duration_s"],1)
            self.assertEqual(row["final_hold_frames"],1);self.assertFalse(row["coverage_credit"])
            with self.assertRaises(FileExistsError):exact_duration(src,raw,dest)
            with self.assertRaisesRegex(ValueError,"SOURCE_HASH"):exact_duration(src,raw,p/"bad.mp4",source_sha="0"*64)
    def test_ltx_dispatch(self):
        with patch("scripts.e412_ltx_runtime.run",return_value={"publish":False}) as invoke:
            self.assertFalse(run_model("ltx-video",{},Path("out"),"test",33)["publish"])
            invoke.assert_called_once()
            with self.assertRaisesRegex(ValueError,"NOT_OUTPAINT"):run_model("ltx-video",{},Path("out"),"test",33,mask="mask.mp4")
