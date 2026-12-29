import unittest
from tools.eval_square_qc3 import paired_curve


class PairedCurveTest(unittest.TestCase):
    def test_marginal_matches_and_subgroups(self):
        a = [["native/RO","front",True,.10],["external/AT","front",False,.35],
             ["native/RO","rear",False,.00]]
        b = [row[:3]+[score] for row,score in zip(a,[.70,.43,.49])]
        c = paired_curve(a,b)
        self.assertEqual(c["70"]["front"]["added"],1)
        self.assertEqual(c["70"]["front"]["lost"],1)
        self.assertEqual(c["71"]["RO_front_near"]["qc3"],0)
        self.assertEqual(c["50"]["rear"]["added"],0)
        self.assertEqual(c["49"]["RO_rear"]["added"],1)

    def test_mismatches(self):
        a = [["native/RO","empty",False,.36]]
        for bad in ([],[["native/AT","empty",False,.36]]):
            with self.assertRaises(ValueError):
                paired_curve(a,bad)
