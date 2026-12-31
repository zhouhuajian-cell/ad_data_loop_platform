from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_rc4_filter import calibrate, margin


class LocalHead(unittest.TestCase):
    def test_separation_and_fixed_polarity(self):
        scores=np.array([[.8,.2,.1,.1],[.25,.1,.65,0.],[.4,.3,.2,.1]])
        gaps=margin(scores)
        self.assertTrue(np.allclose(gaps,[.6,-.4,.1]))
        fit=calibrate([0,2,0],gaps)
        self.assertEqual((fit["retained"],fit["rejected"]),(1.,1.))
        self.assertEqual(fit["cut"],gaps[2])

    def test_fail_on_missing_or_bad_development_examples(self):
        for labels,gaps in [([],[]),([0,0],[.1,.2]),([1,2],[.3,.5]),
                            ([0,1],[.1,np.nan]),([0,1],[.2])]:
            with self.assertRaises(ValueError):
                calibrate(labels,np.array(gaps))

    def test_unequal_number_of_positive_examples(self):
        gaps=np.array([.9,.7,.5,.4,.6,.1])
        r=calibrate([0,0,0,0,1,3],gaps)
        self.assertGreaterEqual(min(r["retained"],r["rejected"]),.5)
