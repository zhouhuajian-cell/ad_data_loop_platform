import sys
from pathlib import Path
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from audit_lane_fork_geometry import branch_geometry
from replay_lane_deceleration import overlaps
from score_lane_deceleration import metrics


def contour(start, end, slope=0, offset=0):
    x = np.linspace(start, end, 121)
    y = x * slope + offset
    return np.vstack(
        [np.c_[x, y - 0.075], np.c_[x, y + 0.075][::-1], [start, y[0] - 0.075]]
    )


class GeometryChecks(unittest.TestCase):
    def test_empty_denominators(self):
        self.assertEqual(
            metrics(dict(tp=0, fp=0, fn=1)), dict(precision=None, recall=0)
        )
        self.assertEqual(
            metrics(dict(tp=0, fp=1, fn=0)), dict(precision=0, recall=None)
        )

    def test_closed_contours_and_blank_lead(self):
        for k, side in ((0.12, "left"), (-0.12, "right")):
            dashes = [contour(4, 6, k), contour(10, 12, k)]
            result = branch_geometry([0, 0], [1, 0], contour(-5, 16), dashes)
            self.assertEqual(result["side"], side)
            self.assertAlmostEqual(result["angle_deg"], 6.84, places=1)
            self.assertIsNone(branch_geometry([0, 0], [-1, 0], contour(-5, 16), dashes))

    def test_parallel_change_or_missing_parent(self):
        main = contour(-5, 16)
        for k in [0, 0.01, 0.12]:
            dashes = [contour(2, 4, k, 0.8), contour(6, 8, k, 0.8)]
            self.assertIsNone(branch_geometry([0, 0], [1, 0], main, dashes))
        for short in [contour(-5, 0), contour(0, 16)]:
            self.assertIsNone(
                branch_geometry(
                    [0, 0], [1, 0], short, [contour(1, 3, 0.2), contour(6, 8, 0.2)]
                )
            )

    def test_local_veto_only(self):
        points = [(40, 15), (40, 16), (40, 17)]
        self.assertTrue(overlaps(points, [400, 400, 420, 500], (720, 1280)))
        self.assertFalse(overlaps(points, [500, 400, 550, 500], (720, 1280)))
        self.assertFalse(overlaps(points[:2], [400, 400, 420, 500], (720, 1280)))
