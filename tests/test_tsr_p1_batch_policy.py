"""Synthetic selection and content regression, no server dependencies."""
import sys
from pathlib import Path
import unittest
import numpy as np
import cv2
from unittest.mock import patch

with patch.object(sys,"path",[str(Path(__file__).resolve().parents[1]/"tools")]+sys.path):
    from tsr_p1_content import choose,similarity
    from tsr_p1_relocate import fit_boundary,iou
    from tsr_p1_rescue import input_frame


def info(k,track,rank=1,q=.8):
    return {k:dict(track_id=track,rank=rank,quality=q)}


def obj(key,name="x"):
    return dict(target_id=key,material=name,visual_check=dict(metrics=dict(correlation=.85)),
                rc10m_check=dict(confidence=.98,iou=.89))


class Policy(unittest.TestCase):
    def test_visibility(self):
        a=np.full((70,70,3),220,np.uint8)
        cv2.putText(a,"70",(11,46),cv2.FONT_HERSHEY_SIMPLEX,1.2,(0,0,0),3)
        b=cv2.convertScaleAbs(a,alpha=.7,beta=16)
        self.assertGreater(similarity(a,b),.96)
        self.assertIsNone(similarity(a,np.zeros_like(b)))

    def test_track_budget(self):
        r={k:dict(objects=[obj(k)]) for k in ("a","b","c","d","e")}
        t={**info("a","A",rank=2),**info("b","A"),**info("c","C",q=.6),**info("d","D")}
        c={k:dict(reasons=[]) for k in r}
        c["d"]["reasons"]=["weak_change"]
        ids,why,n=choose(r,t,c,cap=1)
        self.assertEqual(ids,["b"])
        self.assertEqual(why,dict(a="track_duplicate",b="selected",c="material_cap",
                                 d="weak_change",e="reserved"))
        self.assertEqual(n,{"x":1})
        self.assertFalse(choose(r,t,c,quota={})[0])
        self.assertRaises(ValueError,choose,r,t,c,cap=0)

    def test_whole_frame(self):
        r={"a":dict(objects=[obj("a"),obj("b")])}
        c={"a":dict(reasons=[])}
        self.assertFalse(choose(r,{**info("a","1"),**info("b","2")},c,cap=1)[0])
        self.assertFalse(choose(r,{**info("a","1"),**info("b","1")},c)[0])

    def test_anchors(self):
        f=dict(frame_id="k",targets=[dict(target_id="t",shape="square",box=[30,30,80,80],usable=True)])
        g=dict(frame_id="k",raw_box=[30,30,80,80],box=[29,31,82,81],shape="triangle",
               raw_shape="square",evidence=dict(consistent_masks=3,weakest=.6))
        self.assertEqual(input_frame(f,{"t":g})["targets"][0]["shape"],"triangle")
        self.assertEqual(f["targets"][0]["shape"],"square")
        self.assertRaises(ValueError,input_frame,f,{"t":dict(g,box=[0,0,40,40])})
        self.assertRaises(ValueError,input_frame,f,{"t":dict(g,evidence=dict(consistent_masks=1,weakest=.9))})

    def test_relocation(self):
        a=np.full((180,180,3),120,np.uint8)
        self.assertIsNone(fit_boundary(a,[58,58,122,122]))
        a[50:130,50:130]=(200,60,35)
        pts=np.int32([[90,60],[57,118],[123,118]])
        cv2.fillConvexPoly(a,pts,(240,240,240))
        g=fit_boundary(a,[58,58,122,122])
        self.assertEqual(g["shape"],"square")
        self.assertGreater(iou(g["box"],[50,50,130,130]),.96)
        self.assertIsNone(fit_boundary(a,[10,10,130,130]))
