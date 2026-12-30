"""Synthetic fixtures only; no copies of real frames or library artwork."""
from itertools import permutations
from pathlib import Path
import json
import sys
import unittest

import numpy as np
import cv2

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr32_tri import ASSETS, render


class TestTriangle(unittest.TestCase):
    def setUp(self):
        points=np.array([[112,16],[21,173],[204,173]],np.int32)
        inner=np.rint(points.mean(0)+(points-points.mean(0))*.68).astype(np.int32)
        self.points=points
        self.frame=np.full((200,226,3),76,np.uint8)
        self.rim=(22,18,168)
        cv2.fillConvexPoly(self.frame,points,self.rim)
        cv2.fillConvexPoly(self.frame,inner,(190,205,227))
        cv2.rectangle(self.frame,(75,122),(90,151),(20,21,22),-1)
        self.asset=np.zeros((200,226,4),np.uint8)
        cv2.fillConvexPoly(self.asset,points,(10,10,230,255))
        cv2.fillConvexPoly(self.asset,inner,(255,255,255,255))
        cv2.rectangle(self.asset,(127,118),(144,144),(0,0,0,255),-1)

    def test_only_face_changed_and_old_icon_gone(self):
        before=self.frame.copy()
        image,box,meta=render(self.frame,self.points,self.asset,7)
        self.assertEqual(box,[21,16,204,173])
        self.assertTrue(np.array_equal(before,self.frame))
        background=np.all(before==76,axis=2)
        rim=np.all(before==self.rim,axis=2)
        self.assertTrue(np.array_equal(before[background],image[background]))
        self.assertTrue(np.array_equal(before[rim],image[rim]))
        self.assertGreater(image[124:149,78:89].mean(),190)
        self.assertLess(image[122:141,130:141].mean(),50)
        self.assertGreater(np.std(image[116:130,99:109,1]),.5)
        transition=image[130,122:131,0]
        self.assertTrue(((transition>40)&(transition<175)).any())
        self.assertEqual(meta["method"],"v3.2-triangle")
        json.dumps(meta,allow_nan=False)

    def test_order_invariance_and_seed(self):
        ref=render(self.frame,self.points,self.asset,'sample')[0]
        for points in permutations(self.points.tolist()):
            self.assertTrue(np.array_equal(ref,render(self.frame,points,self.asset,'sample')[0]))
        self.assertFalse(np.array_equal(ref,render(self.frame,self.points,self.asset,'other')[0]))

    def test_reject_invalid_geometry_missing_border_or_wrong_material(self):
        for bad in ([],[[0,0]],[[10,10],[100,110],[80,90]],
                    [[112,16],[21,173],[204,240]],[[112,16],[21,173],[204,float("nan")]],
                    [[52,60],[142,60],[98,135]]):
            self.assertIsNone(render(self.frame,bad,self.asset,5))
        self.assertIsNone(render(np.full_like(self.frame,215),self.points,self.asset,0))
        self.assertIsNone(render(self.frame,self.points,self.asset[:,:,:3],0))
        self.assertIsNone(render(self.frame,self.points,np.zeros_like(self.asset),0))
        circle=np.zeros_like(self.asset)
        cv2.circle(circle,(112,95),80,(20,20,240,255),15)
        self.assertIsNone(render(self.frame,self.points,circle,0))

    def test_country_assets(self):
        self.assertNotIn("WARNING_TURNRIGHT",ASSETS["CZ"])
        for cc,assets in ASSETS.items():
            for code,path in assets.items():
                self.assertTrue(path.startswith(cc+"/"))
                self.assertTrue(path.endswith(".png"))


if __name__=="__main__":
    unittest.main()
