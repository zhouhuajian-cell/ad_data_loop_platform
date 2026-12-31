import sys
import unittest
import importlib.util
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_binary as face
from perception_engine import binary_signs


@unittest.skipUnless(importlib.util.find_spec("scipy"),"scientific runtime")
class Binary(unittest.TestCase):
    def setUp(self):
        self.params=dict(version=face.VERSION,weights=np.r_[20.,np.zeros(768)],low=.1,high=.9)
        self.x=np.zeros((1,768))
        self.x[0,[0,384]]=1.

    def test_label_and_fine_confidence_are_never_inputs(self):
        hits=[dict(score=.12,fine_code="Other",fine_score=0.),dict(score=.12,fine_code="Ban_Turn",fine_score=.98)]
        auto,review=binary_signs(hits,np.repeat(self.x,2,axis=0),self.params)
        self.assertEqual(len(auto),2)
        self.assertFalse(review)
        self.assertEqual(auto[0]["face_score"],auto[1]["face_score"])
        self.assertTrue(all(h["needs_review"] and not h["training_eligible"] for h in auto))
        self.assertNotIn("face_score",hits[0])

    def test_back_or_negative_not_recovered(self):
        hits=[dict(score=.93,decision="back"),dict(score=.8,simulation_only=True),dict(score=.1,decision="reject")]
        self.assertFalse(binary_signs(hits,np.repeat(self.x,3,axis=0),self.params)[0])
        self.assertFalse(binary_signs([dict(score=.95)],-self.x,self.params)[0])
        self.assertFalse(binary_signs([dict(score=.08)],self.x,self.params)[0])

    def test_conflict_and_strong_recovery(self):
        t=dict(veto=.1,rescue=.8)
        self.assertEqual(face.combine_face("front",.07,t),"review")
        self.assertEqual(face.combine_face("review",.82,t),"front")
        self.assertEqual(face.combine_face("back",1.,t),"back")
        self.assertEqual(face.combine_face("reject",1.,t),"reject")

    def test_malformed_evidence(self):
        with self.assertRaises(ValueError):
            binary_signs([dict(score=.5)],np.zeros((1,768)),self.params)
        with self.assertRaises(ValueError):
            binary_signs([],self.x,self.params)
        with self.assertRaises(ValueError):
            binary_signs([dict(score=np.nan)],self.x,self.params)
        self.assertEqual(binary_signs([],[],self.params),([],[]))
