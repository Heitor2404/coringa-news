import json,tempfile,unittest
from pathlib import Path
from scripts.kaggle_vace_smoke import fixture,sha,MODEL,N,FPS,W,H
from scripts.visual_recovery_mp4 import encode
from scripts.verify_kaggle_vace_smoke import verify,EXPECTED_REVISION

class VerifyKaggleTests(unittest.TestCase):
    def test_media_verified_not_production(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);frames=root/"frames";frames.mkdir()
            _,_,originals=fixture()
            for i,original in enumerate(originals):
                im=Image.new("RGB",(W,H),"#558877")
                im.paste(original,(0,(H-original.height)//2))
                im.save(frames/f"{i:05}.png")
            out=root/"protected.mp4";encode(frames,out,True)
            s={"status":"SMOKE_INFERENCE_COMPLETE_PENDING_ART_REVIEW","model":MODEL,"revision":EXPECTED_REVISION,
               "synthetic_input":True,"publish":False,"coverage_credit":False,"production_authorized":False,
               "protected_pixels":True,"frames":N,"fps":FPS,"duration_s":N/FPS,"inference_s":1,
               "gpu":{"name":"test fixture","count":1,"vram_bytes":16*1024**3},"output_sha256":sha(out)}
            p=root/"summary.json";p.write_text(json.dumps(s))
            self.assertFalse(verify(root)["production_authorized"])
            s["output_sha256"]="0"*64;p.write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError,"HASH_INVALID"):verify(root)
            s["output_sha256"]=sha(out);s["coverage_credit"]=True;p.write_text(json.dumps(s))
            with self.assertRaisesRegex(ValueError,"RECEIPT_INVALID"):verify(root)
if __name__=="__main__":unittest.main()
