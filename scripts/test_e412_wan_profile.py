"""Synthetic round-trip proves the approved seam profile is wired, not AI quality."""
import json,tempfile,unittest,copy
from pathlib import Path
from PIL import Image
from scripts.visual_recovery_mp4 import ff,decode
from scripts.visual_recovery_executor import digest
from scripts.e412_recovery_bundle import export_window,import_result
from scripts.e412_recovery_art_bridge import attach
from scripts.visual_recovery_contract import protected_canvas
from scripts.visual_recovery_regenerate import seam_geometry
class TestProfile(unittest.TestCase):
    def test_regenerated_transport_and_art_bridge(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);pub=p/"public";assets=pub/"film_editorial";assets.mkdir(parents=True)
            source=p/"src.mp4";ff("-f","lavfi","-i","testsrc2=size=160x90:rate=16","-frames:v",16,"-c:v","libx264","-threads",2,source)
            sh=digest(source);source.rename(assets/(sh+".mp4"));source=assets/(sh+".mp4")
            work=p/"work";bundle=p/"bundle";result=p/"result";result.mkdir()
            exp=export_window(source,work,bundle,shot_id="n1",start_s=.25,span_s=.5,prompt="Extend",profile="wan-regenerated")
            key=exp["request_sha256"];self.assertEqual(exp["request"]["profile"],"wan-regenerated")
            decode(bundle/"mask.mp4",p/"masks",9)
            with Image.open(next((p/"masks").glob("*.png"))) as mask:
                self.assertEqual(mask.convert("L").getpixel((216,262)),255)
                self.assertEqual(mask.convert("L").getpixel((216,383)),0)
            raw=result/"generated.mp4";ff("-f","lavfi","-i","color=c=blue:s=432x768:r=16","-frames:v",9,"-c:v","libx264","-threads",2,raw)
            (result/"result.json").write_text(json.dumps({"status":"GENERATED_PENDING_REVIEW","request_sha256":key,"generated_sha256":digest(raw),"publish":False,"coverage_credit":False}))
            out=p/"out.mp4";row=import_result(source,work,bundle,result,out,expected_request_sha=key)
            self.assertEqual(row["profile"],"wan-regenerated");self.assertFalse(row["protected_pixels"])
            shot={"id":"n1","type":"video","asset":"film_editorial/"+source.name,"source_in_seconds":.25,"start":0,"end":.5,"evidence":"representative"}
            props={"preview":True,"private_review_only":True,"documentary_media_preview":True,"shots":[shot]}
            bad=copy.deepcopy(props);bad["shots"][0]["evidence"]="direct"
            with self.assertRaisesRegex(ValueError,"ILLUSTRATION-ONLY"):attach(bad,"n1",out,pub,row["sha256"],profile=row["profile"])
            with self.assertRaisesRegex(ValueError,"PROTECTED-PIXELS"):attach(copy.deepcopy(props),"n1",out,pub,row["sha256"])
            rec=attach(props,"n1",out,pub,row["sha256"],profile=row["profile"])
            self.assertFalse(rec["coverage_credit"]);self.assertFalse(rec["protected_pixels"])
