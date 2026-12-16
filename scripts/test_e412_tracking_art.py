import unittest
import numpy as np
from src.v4.tracking_art_e412 import mask_bbox,verify_track,camera_route
class T(unittest.TestCase):
    def test_mask(self):
        a=np.zeros((100,100),bool);a[20:40,10:30]=True
        self.assertEqual(mask_bbox(a),[.1,.2,.3,.4])
        self.assertIsNone(mask_bbox(np.zeros_like(a)))
    def test_routes(self):
        boxes=[[.2+i*.002,.3,.3+i*.002,.5] for i in range(33)]
        anchors={0:boxes[0],16:boxes[16],32:boxes[32]}
        r=camera_route(1280,720,boxes,anchors)
        self.assertEqual(r["status"],"NATIVE_CROP_PRIVATE_REVIEW")
        self.assertLessEqual(r["max_upscale"],1.25)
        self.assertEqual(len(r["crops"]),33)
        self.assertFalse(r["coverage_credit"])
        wide=[[.05,.2,.95,.7]]*33
        self.assertEqual(camera_route(1280,720,wide,{0:wide[0],32:wide[-1]})["status"],"NEEDS_WAN_OR_INTEGRAL")
        self.assertEqual(verify_track([boxes[0],None],{0:boxes[0],1:boxes[0]}),"MASK_MISSING")
        self.assertEqual(verify_track(boxes,{0:boxes[0],32:[.8,.8,.9,.9]}),"ANCHOR_DISAGREEMENT")
