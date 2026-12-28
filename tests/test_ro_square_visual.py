from collections import Counter
import unittest

from tools import ro_square_visual as v


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(index=4, sha="source", box=[1, 2, 3, 4])
        self.checks = [
            dict(
                self.row,
                asset=name,
                shape="square",
                stage="jpeg",
                jpeg_sha=name,
                pixel=True,
                status="unchecked",
                reason="test",
                rc10m=True,
                joint=False,
                conf=0.5,
                iou=0.7,
            )
            for name in reversed(v.NAMES)
        ]

    def review(self):
        return v.join([self.row], [[v.NAMES[0]]], self.checks, v.READS[:1])[0]

    def test_order(self):
        self.assertEqual(self.review()["asset"], v.NAMES[0])
        self.assertEqual(Counter(r.split()[0] for r in v.READS), dict(C=22, U=15, D=13))
        for line in v.READS:
            self.assertEqual(len(line.split(" ", 6)), 7)

    def test_wrong_jpeg(self):
        self.checks[-1]["jpeg_sha"] = "other"
        with self.assertRaises(ValueError):
            self.review()

    def test_wrong_other_asset_box(self):
        self.checks[0]["box"] = [0, 0, 3, 4]
        with self.assertRaises(ValueError):
            self.review()

    def test_incomplete_and_duplicate(self):
        self.checks.append(self.checks[0])
        with self.assertRaises(ValueError):
            self.review()
        self.checks = self.checks[:-2]
        with self.assertRaises(ValueError):
            self.review()
