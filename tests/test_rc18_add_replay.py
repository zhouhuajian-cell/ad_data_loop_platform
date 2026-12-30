"""Regression cases for RC10M-preserving supplement and ambiguous size boundaries."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from rc18_add_replay import augment, select, stats


class ReplayTests(unittest.TestCase):
    primary = [([0, 0, 40, 40], .92)]
    other = [50, 0, 80, 30]

    def test_union_prefers_primary_and_deduplicates(self):
        candidate = [([0, 0, 42, 42], .99), (self.other, .84), (self.other, .9), ([90, 90, 100, 100], .95)]
        out = augment(self.primary, candidate)
        self.assertEqual(out[:1], self.primary)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[1][0], self.other)
        self.assertAlmostEqual(out[1][1], .09)

    def test_existing_only_never_promotes_an_empty_frame(self):
        small = [([0, 0, 20, 20], .89)]
        self.assertEqual(augment(small, [(self.other, .97)], True), small)
        self.assertEqual(augment([], [(self.other, .97)], True), [])

    def test_legacy_primary_small_and_rescue_gate(self):
        small = [([0, 0, 20, 20], .89)]
        candidates = [([0, 0, 25, 25], .99, -1), (self.other, .58, .75)]
        self.assertEqual(select(small, candidates, .86, 1.), small)
        self.assertEqual(select(small, candidates, .86, .65), small + [(self.other, .58)])

    def test_ignore_and_nonmatching_frames(self):
        truth = dict(front=[], ignore=[[0, 0, 40, 40]])
        self.assertEqual(stats(truth, self.primary)["eh"], 0)
        self.assertEqual(stats(truth, [(self.other, .9)])["eh"], 1)
        truth = dict(front=[self.other], ignore=[])
        r = stats(truth, self.primary)
        self.assertEqual((r["hit_img"], r["actual_img"], r["pred_img"]), (0, 1, 1))

    def test_match_before_size_gating(self):
        r = stats(dict(front=[[0, 0, 25, 25]], ignore=[]), [([0, 0, 23, 23], .98)])
        self.assertEqual((r["tp_pred"], r["tp_gt"], r["hit_img"]), (0, 1, 0))


if __name__ == "__main__":
    unittest.main()
