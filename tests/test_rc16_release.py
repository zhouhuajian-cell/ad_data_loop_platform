import sys, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc16_release import CLASSES, decide, supported, refine, score


class ReleaseGate(unittest.TestCase):
    def test_only_confident_release(self):
        for i in range(1,4):
            v=np.zeros(4);v[0]=.1;v[i]=.9
            self.assertEqual(decide([1,1,25,26],'Other',v),CLASSES[i])
            v[0]=.11;v[i]=.89
            self.assertEqual(decide([1,1,25,26],'Other',v),'Other')

    def test_geometry(self):
        for box in ([1,1,24,28],[1,1,120,26],[0,0,25,71]):
            self.assertEqual(decide(box,'Other',np.array([0.,1.,0.,0.])), 'Other')

    def test_preserve_rare_and_wrong_unrelated(self):
        labels=['E_SIGN_PEDESTRIAN_ZONE_END','E_SIGN_BICYCLE_STREET_END','E_SIGN_CITY_LIMIT','Warning_Child']
        result=refine({'boxes':[[1,2,51,53]]*4},{},None,labels,np.zeros((4,64,64,3),np.uint8))
        self.assertEqual(result,labels)
        self.assertIsNot(result,labels)

    def test_invalid_probability(self):
        for p in ([0,0,0,0],[0,1.,.01,0],[0,np.nan,0,1],[-.1,1.1,0,0]):
            with self.assertRaises(ValueError):decide([1,1,50,52],'Other',np.array(p))

    def test_length(self):
        with self.assertRaises(ValueError):refine({'boxes':[]},{},None,['Other'],[])

    def test_empty(self):
        self.assertEqual(refine({'boxes':[]},{},None,[],[]),[])

    def test_cross_check(self):
        for ci,wi in ((2,4),(3,2)):
            box=[2,3,47,48]
            p=np.zeros(4);p[ci]=.3;p[0]=.7
            vote=np.zeros(20);vote[0]=.48;vote[wi]=.52
            self.assertEqual(supported(box,'Other',p,vote,vote),CLASSES[ci])
            disagree=np.zeros(20);disagree[0]=1.
            self.assertEqual(supported(box,'Other',p,vote,disagree),'Other')
            p[ci]=.24;p[0]=.76
            self.assertEqual(supported(box,'Other',p,vote,vote),'Other')
            with self.assertRaises(ValueError):supported(box,'Other',p,vote,vote[:18])

    def test_restrictions_without_calibration(self):
        vote=np.zeros(20);vote[15]=1.
        self.assertEqual(supported([0,0,40,40],'Other',np.array([0.,1,0,0]),vote,vote),'Other')
