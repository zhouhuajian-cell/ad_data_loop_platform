import unittest

from tools.ro_multi_asset import ASSETS, failure, margin, neighbors, select, winner
from tools import ro_shape_render


class ReplayTests(unittest.TestCase):
    def test_baseline(self):
        self.assertEqual(ASSETS, ro_shape_render.ASSETS)
        box = [0, 0, 20, 20]
        self.assertEqual(neighbors(dict(all_boxes=[box, box]), box), [box])

    def test_selection(self):
        pool = [(str(i), str(i), "up", None) for i in range(7)]
        pool.extend([("0", "copy", "up", None), ("!", "wrong", "down", None)])
        for items in (pool, pool[::-1]):
            chosen = select(items, "6", "up")
            self.assertEqual([a[1] for a in chosen], list("60123"))
        self.assertEqual(len(select(pool, "6", None)), 1)

    def test_margin_and_ties(self):
        metrics = dict(fill=.675, contour_w=20, contour_h=20, bright_diff=-19)
        self.assertEqual(margin(metrics, [0, 0, 20, 20]), .5)
        rejected = dict(stage="protected", margin=None)
        self.assertIsNone(winner([rejected]))
        good = dict(stage="pixel", margin=.5)
        self.assertEqual(winner([rejected, dict(good, margin=.1), good, good]), 2)

    def test_failure(self):
        self.assertEqual(failure([dict(reason="reject", pixel_check=None),
                                  dict(reason="failed", pixel_check=dict(reason="Gate2_edge_jump_40"))]),
                         "Gate2")
