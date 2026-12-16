import json,tempfile,unittest
from pathlib import Path
from scripts.e412_recovery_bundle import export_window,validate_bundle,import_result
from scripts.visual_recovery_mp4 import ff
from scripts.visual_recovery_executor import digest

class ExchangeTests(unittest.TestCase):
    def test_roundtrip_and_request_binding(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/"source.mp4";work=root/"work";bundle=root/"bundle";result=root/"result";result.mkdir()
            ff("-f","lavfi","-i","testsrc2=size=160x90:rate=16","-frames:v",32,"-c:v","libx264","-threads",2,source)
            exp=export_window(source,work,bundle,shot_id="n1",start_s=.5,span_s=.5,prompt="Extend landscape")
            key=exp["request_sha256"]
            self.assertFalse(exp["transfer_authorized"])
            self.assertEqual(validate_bundle(bundle,key)["frames"],9)
            self.assertEqual({p.name for p in bundle.iterdir()},{"conditioning.mp4","mask.mp4","request.json"})
            generated=result/"generated.mp4"
            ff("-f","lavfi","-i","color=c=green:s=432x768:r=16","-frames:v",9,"-c:v","libx264","-threads",2,generated)
            receipt={"status":"GENERATED_PENDING_REVIEW","request_sha256":"0"*64,"generated_sha256":digest(generated),"publish":False,"coverage_credit":False}
            (result/"result.json").write_text(json.dumps(receipt))
            with self.assertRaisesRegex(ValueError,"RESULT_BINDING"):import_result(source,work,bundle,result,root/"out.mp4",expected_request_sha=key)
            receipt["request_sha256"]=key;(result/"result.json").write_text(json.dumps(receipt))
            candidate=import_result(source,work,bundle,result,root/"out.mp4",expected_request_sha=key)
            self.assertFalse(candidate["generator_attested"])
            self.assertFalse(candidate["coverage_credit"])
            self.assertEqual(candidate["sha256"],digest(root/"out.mp4"))
            (bundle/"mask.mp4").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError,"MEDIA_HASH"):validate_bundle(bundle,key)
if __name__=="__main__":unittest.main()
