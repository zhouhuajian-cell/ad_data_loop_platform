import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_rc4_summary import compare, metric


def make(tp,fp=1):
    return {k:metric(tp,fp,100-tp) for k in ("frame","iou50","iou75","iou85")}


class SummaryGate(unittest.TestCase):
    def test_strict_recall_floor(self):
        _,issues=compare(make(90),{"production":make(80)})
        self.assertIn("target.iou50.r",issues)
        self.assertIn("target.frame.r",issues)
        self.assertEqual(compare(make(91),{"production":make(80)})[1],[])

    def test_prevent_release_on_regression(self):
        _,issues=compare(make(95),{"production":make(96)})
        self.assertIn("production.iou85.r",issues)
        self.assertIn("production.frame.r",issues)

    def test_inconsistent_rates_or_support(self):
        for k,v in (("p",1.),("fn",10)):
            row=make(98)
            row["iou50"][k]=v
            with self.assertRaises(ValueError):
                compare(row,{"production":make(95)})
