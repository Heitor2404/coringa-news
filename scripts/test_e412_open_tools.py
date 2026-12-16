import unittest,json
from src.v4.descoberta_extra_e412 import loc_video,peertube
from src.v4.descoberta_universal_e407 import valid
from src.v4.camera_reframe_e412 import plan_vertical,relative_displacement,optical_flow_pair

class T(unittest.TestCase):
    def test_sources(self):
        class Transport:
            def get(self,url,hosts,lim):
                if "loc.gov" in url:return json.dumps({"results":[{"url":"https://www.loc.gov/item/123/","title":"test film"},{"url":"https://example.com/item/123/"}]}).encode()
                return json.dumps({"data":[{"url":"https://video.example.org/w/abc","name":"test","duration":30,"licence":{"label":"CC BY"}},{"url":"https://video.example.org/w/xyz","duration":30,"nsfw":True}]}).encode()
        for fn in (loc_video,peertube):
            self.assertEqual(fn(Transport(),"image","test"),[])
            rows=fn(Transport(),"video","test");self.assertEqual(len(rows),1)
            self.assertTrue(valid(rows[0]));self.assertFalse(rows[0]["download_authorized"]);self.assertFalse(rows[0]["coverage_credit"])
    def test_crop(self):
        boxes=[[[.1+i*.04,.2,.2+i*.04,.7]] for i in range(15)]
        p=plan_vertical(1920,1080,boxes);self.assertEqual(p["status"],"CANDIDATE_PRIVATE_REVIEW")
        for (x,y,w,h),[b] in zip(p["crops"],boxes):
            self.assertEqual(w*16,h*9);self.assertLessEqual(x,b[0]*1920);self.assertGreaterEqual(x+w,b[2]*1920)
            self.assertLessEqual(y,b[1]*1080);self.assertGreaterEqual(y+h,b[3]*1080)
        self.assertEqual(plan_vertical(1920,1080,[[[.05,.2,.95,.8]]])["reason"],"ANCHORS_CANNOT_FIT")
        self.assertEqual(plan_vertical(1920,1080,[[]])["reason"],"MISSING_ANCHOR")
        self.assertEqual(plan_vertical(640,360,boxes)["reason"],"SOURCE_RESOLUTION")
    def test_motion(self):
        self.assertEqual(relative_displacement([8]*10,[8]*4),0)
        self.assertEqual(relative_displacement([8]*10,[15]*4),7)
        self.assertIsNone(relative_displacement([8]*2,[15]*4))
    def test_optical_flow(self):
        import cv2,numpy as np
        rng=np.random.default_rng(42)
        bg=rng.integers(0,256,(240,320,3),dtype=np.uint8)
        obj=rng.integers(0,256,(64,64,3),dtype=np.uint8)
        a=bg.copy();a[90:154,100:164]=obj
        for dx in (5,13):
            b=cv2.warpAffine(bg,np.float32([[1,0,5],[0,1,0]]),(320,240))
            b[90:154,100+dx:164+dx]=obj
            result=optical_flow_pair(a,b,(104,94,160,150))
            self.assertIsNotNone(result);self.assertAlmostEqual(result,dx-5,delta=2)
