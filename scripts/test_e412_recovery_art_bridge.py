import tempfile,unittest,copy
from pathlib import Path
from scripts.visual_recovery_mp4 import ff,prepare,finalize
from scripts.visual_recovery_executor import digest
from scripts.e412_recovery_art_bridge import attach

class ArtBridgeTests(unittest.TestCase):
    def test_exact_window_private_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);public=root/"public";assets=public/"film_editorial";assets.mkdir(parents=True)
            source=root/"source.mp4";fixture=root/"fixture.mp4"
            ff("-f","lavfi","-i","testsrc2=size=160x90:rate=16","-frames:v",32,"-c:v","libx264","-threads",2,source)
            ff("-f","lavfi","-i","color=c=blue:s=432x768:r=16","-frames:v",9,"-c:v","libx264","-threads",2,fixture)
            src_hash=digest(source);source.rename(assets/(src_hash+".mp4"));source=assets/(src_hash+".mp4")
            prepare(source,root/"work",9,.5)
            recovered=root/"recovered.mp4";finalize(root/"work",fixture,recovered,9)
            shot={"id":"n1","type":"video","asset":"film_editorial/"+source.name,"source_in_seconds":.5,"start":0,"end":.5}
            props={"preview":True,"private_review_only":True,"documentary_media_preview":True,"shots":[shot]}
            wrong=copy.deepcopy(props);wrong["shots"][0]["source_in_seconds"]=0
            with self.assertRaisesRegex(ValueError,"PROTECTED-PIXELS"):attach(wrong,"n1",recovered,public,digest(recovered))
            wrong=copy.deepcopy(props);wrong["private_review_only"]=False
            with self.assertRaisesRegex(ValueError,"PRIVATE-ONLY"):attach(wrong,"n1",recovered,public,digest(recovered))
            with self.assertRaisesRegex(ValueError,"CANDIDATE-HASH"):attach(props,"n1",recovered,public,"0"*64)
            result=attach(props,"n1",recovered,public,digest(recovered))
            self.assertFalse(result["coverage_credit"])
            self.assertFalse(result["generator_attested"])
            self.assertEqual(shot["asset"],"film_editorial/"+source.name)
            self.assertTrue((public/shot["documentary_recovery_preview"]["asset"]).exists())
if __name__=="__main__":unittest.main()
