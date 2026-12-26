from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from tsr_rc4_joint import quality


class EndToEnd(unittest.TestCase):
    def test_right_location_wrong_label_is_both_fp_and_fn(self):
        truth=[dict(box=[1,1,23,23],code="Ban_Turn")]
        pred=[dict(truth[0],code="Ban_NoEntry",score=.95,confidence=.99)]
        row=quality([(truth,pred)],["Other","Ban_Turn","Ban_NoEntry"])
        self.assertEqual(row["detection"]["iou50"]["tp"],1)
        self.assertEqual(row["classified"]["tp"],0)
        for k in ("fp","fn"):
            self.assertEqual(row["classified"][k],1)
            self.assertEqual(row["frame_class"][k],1)

    def test_confidence_other_and_duplicates(self):
        gt=dict(box=[5,5,45,45],code="Ban_Turn")
        high=dict(gt,score=.91,confidence=.95)
        low=dict(high,confidence=.69)
        other=dict(high,code="Other")
        results=quality([([gt],[high,high]),([gt],[low]),([gt],[other]),([],[])],["Other","Ban_Turn"])
        self.assertEqual(results["classified"]["tp"],1)
        self.assertEqual(results["classified"]["fn"],2)
        self.assertEqual(results["classified"]["fp"],1)
        self.assertEqual(results["frame_class"]["fp"],0)
