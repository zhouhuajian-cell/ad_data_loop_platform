import unittest
from pathlib import Path
import sys
import numpy as np
import cv2
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr34_noentry import paint
from tsr33_camera import response

class SignTests(unittest.TestCase):
    def test_remove_old_lip(self):
        src=np.full((180,180,3),85,np.uint8)
        cv2.circle(src,(90,90),75,(51,46,173),-1)
        cv2.circle(src,(90,90),58,(12,10,42),-1)
        cv2.circle(src,(90,90),56,(215,215,215),-1)
        cv2.putText(src,"60",(54,106),0,1.7,(15,15,15),4)
        template=np.zeros((151,151,4),np.uint8)
        cv2.circle(template,(75,75),74,(22,20,222,255),-1)
        cv2.rectangle(template,(13,62),(137,88),(255,255,255,255),-1)
        out,meta,seam=paint(src,(15,15,165,165),template,1)
        y,x=np.mgrid[:180,:180]
        rr=np.hypot(x-90,y-90)
        self.assertTrue(np.array_equal(src[rr>=75],out[rr>=75]))
        self.assertTrue(np.all(out[90,90]>190))
        self.assertLess(seam(out),seam(src)*.2)
        self.assertIsNone(paint(np.zeros_like(src),(15,15,165,165),template,1))

    def test_response_is_local(self):
        src=np.random.default_rng(1).integers(0,255,(96,96,3),dtype=np.uint8)
        mask=np.zeros((96,96),bool)
        mask[20:68,20:68]=True
        z=src.copy()
        z[mask]//=2
        out,_=response(src,z,mask,42)
        self.assertTrue(np.array_equal(src[~mask],out[~mask]))
        self.assertTrue(np.array_equal(out,response(src,z,mask,42)[0]))
