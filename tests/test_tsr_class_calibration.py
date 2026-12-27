import sys
import unittest
import importlib.util
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))


@unittest.skipUnless(importlib.util.find_spec("scipy"),"scientific runtime")
class TestTSRCut(unittest.TestCase):
    def setUp(self):
        import tsr_class_calibration
        self.module=tsr_class_calibration

    def box(self,score=.8):
        return dict(score=score,box=[2,3,11,12],tsr_class="warning",rerank_version=self.module.ranker.VERSION)

    def test_sparse_unchanged_and_review_separate(self):
        policy=self.module.calibrate([([self.box()],[self.box()])],.7)
        self.assertEqual(policy["cuts"],{})
        raw=[self.box(.7),self.box(.2)]
        before,review=self.module.select(raw,policy)
        self.assertTrue(review[0]["needs_review"])
        self.assertEqual(len(before),1)
        self.assertNotIn("decision",raw[0])

    def test_improve_separable_group(self):
        # Enough support to move a cutoff without changing the correct count.
        valid=([self.box()],[self.box(.97)])
        wrong=([self.box()],[self.box(.97),dict(self.box(.61),box=[20,22,33,37])])
        policy=self.module.calibrate([valid]*36+[wrong]*15,.60)
        self.assertGreater(policy["cuts"]["warning"],.61)
        self.assertEqual(policy["after"]["box"]["fp"],0)
        self.assertEqual(policy["after"]["box"]["tp"],51)

    def test_mismatch_and_nonfinite(self):
        with self.assertRaises(ValueError):
            self.module.select([],dict(version="retired"))
        with self.assertRaises(ValueError):
            self.module.select([self.box(float("nan"))],
                dict(version=self.module.VERSION,parent=self.module.BASE,cuts={},fallback=.5))
