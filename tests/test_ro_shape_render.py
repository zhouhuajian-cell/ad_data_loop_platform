import unittest

from tools.ro_shape_render import ASSETS, neighbors, summarize


class ReplayTests(unittest.TestCase):
    def setUp(self):
        box = [1, 2, 3, 4]
        self.row = dict(group=0, sha="test", boxes=[box], all_boxes=[box, box])
        self.results = [dict(sha="test", box=box, shape=s, stage="source", reason="reject")
                        for s in ASSETS]

    def test_preserves_duplicate_neighbor(self):
        self.assertEqual(neighbors(self.row, self.row["boxes"][0]), self.row["boxes"])
        self.assertEqual(len(self.row["all_boxes"]), 2)

    def test_zero_one_multiple(self):
        for i, key in enumerate(("none", "circle", "circle+square")):
            summary = summarize([self.row], self.results)
            self.assertEqual(summary["solutions"], {key: 1})
            self.assertEqual(sum(summary["rejected_attempts"].values()), 0 if i else 3)
            self.results[i].update(stage="pixel", reason="model_unavailable", status="unchecked")

    def test_reject_incomplete_duplicate_or_misaligned(self):
        for results in (self.results[:-1], self.results * 2, self.results[::-1]):
            with self.assertRaises(ValueError):
                summarize([self.row], results)
