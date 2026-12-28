import unittest

import numpy as np

from tools.ro_pixel_study import adjust, metrics, summary


class PixelStudy(unittest.TestCase):
    def test_taper_and_exclusion(self):
        patch = np.full((13, 13, 3), 100, np.uint8)
        mask = np.zeros((13, 13), bool)
        mask[2:-2, 2:-2] = True
        mask[3, 3] = False
        adjust(patch, mask, -24)
        self.assertTrue((patch[~mask] == 100).all())
        self.assertTrue(76 < patch[2, 6, 0] < 100)
        self.assertEqual(patch[6, 6, 0], 76)

    def test_signed_metrics_at_boundary(self):
        original = np.full((40, 40, 3), 100, np.uint8)
        decoded = original.copy()
        decoded[3:17, 3:17] = 62
        result = metrics(original, decoded, [0, 0, 20, 20])
        self.assertEqual(result["edge"], -38)
        self.assertAlmostEqual(result["bright"], -38*14**2/16**2)

    def test_frame_dedup(self):
        rows = [dict(pixel=True, primary=True)]*2
        good = dict(ok=True)
        item = dict(raw=True, base=good, final=good, sha="fixture")
        stats = summary(rows, [item, item])
        self.assertEqual(stats["True/final"], (2, 1))
        self.assertEqual(stats["damage"], 0)
