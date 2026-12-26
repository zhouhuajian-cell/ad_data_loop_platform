from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_fusion
from tsr_assets import identify
from tsr_acceptance import blockers


class GuardedFusion(unittest.TestCase):
    def test_preserve_original_and_deny_duplicate(self):
        original=dict(box=[1,2,50,60],score=.51,priority=True,source="tsr_sign.pt")
        weak=dict(box=[81,20,99,45],score=.55)
        strong=dict(weak,score=.86)
        hits=tsr_fusion.merge([original],[strong,weak,dict(original,score=.9)],.8,"v1")
        self.assertEqual(len(hits),2)
        self.assertIs(hits[0],original)
        self.assertEqual(original["score"],.51)
        self.assertFalse(hits[1]["priority"])
        self.assertTrue(hits[1]["added_by_country"])
        self.assertNotIn("added_by_country",strong)

    def test_reject_unpaired_replay(self):
        with self.assertRaises(ValueError):
            tsr_fusion.compare({"a":[]},{},{},'v1',.9)
        with self.assertRaises(ValueError):
            tsr_fusion.policy({"CN":dict(detector="v1",floor=.8)},["CN"])

    def test_strict_location_gate(self):
        original=dict(box=[1,2,50,60],score=.5)
        truth={"1":[original],"2":[original]}
        before={"1":[original],"2":[]}
        extra={"1":[],"2":[dict(box=[9,2,58,60],score=.85)]}
        self.assertIn("iou85.p",tsr_fusion.compare(truth,before,extra,"v1",.6)["drops"])
        self.assertGreater(tsr_fusion.calibrate(truth,before,extra,"v1"),.85)

    def test_asset_semantics(self):
        self.assertEqual(identify(Path("speed_limit_50_v2_circ.png")),("max_speed",50))
        self.assertEqual(identify(Path("prohibition_no_parking.png")),(None,None))
        self.assertEqual(identify(Path("prohibition_no_entry_v3_circ.png")),("Ban_NoEntry",None))
        self.assertEqual(identify(Path("speed_limit.png")),(None,None))
