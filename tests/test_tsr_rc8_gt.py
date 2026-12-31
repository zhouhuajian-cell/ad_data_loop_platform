import sys
from pathlib import Path
import random
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
if not sys.platform.startswith("linux"):
    raise unittest.SkipTest("Training archive verification requires the Linux training environment")

from tsr_rc8_gt import carve, safe_views, intersects, contains, pad, MARGIN
from tsr_rc8_roads import identity
from tsr_rc8_mine import union, sources


class SalvageTests(unittest.TestCase):
    def test_ignore_buffer_and_no_half_labels(self):
        signs = [(2, 380, 240, 402, 292), (0, 100, 224, 128, 248), (3, 680, 102, 738, 162)]
        hidden = [(410, 215, 500, 295)]
        views = list(safe_views((900, 540), signs, hidden, range(3), 4, False))
        self.assertEqual({i for _, _, ids in views for i in ids}, {1, 2})
        for rect, labels, ids in views:
            self.assertEqual(len(labels), len(ids))
            self.assertFalse(intersects(rect, pad(hidden[0], MARGIN)))
            self.assertFalse(intersects(rect, signs[0][1:]))

    def test_no_unsafe_fallback(self):
        box = (31, 29, 58, 69)
        self.assertIsNone(carve((0, 0, 500, 600), box, [box], [(55, 66, 93, 121)]))
        self.assertIsNone(carve((0, 0, 85, 120), box, [box], []))
        self.assertEqual(list(safe_views((800, 480), [], [], [], 1, False)), [])

    def test_uncertain_border_exclusion(self):
        signs = [(1, 140, 200, 172, 235), (4, 392, 235, 434, 307)]
        blocked = [(0, -13, 365, 108)]
        rect, lines, ids = next(safe_views((800, 480), signs, blocked, range(2), 1, False))
        self.assertEqual(ids, [0, 1])
        self.assertGreaterEqual(rect[1], 124)
        self.assertEqual(len(lines), 2)

    def test_arbitrary_carving_is_complete(self):
        rng = random.Random(20261227)
        def sample():
            l, t = rng.randrange(1600), rng.randrange(850)
            return (l, t, l+rng.randrange(5, 180), t+rng.randrange(6, 220))
        for _ in range(200):
            signs = [(2, *sample()) for _ in range(14)]
            unknown = [sample() for _ in range(3)]
            for zoom in (False, True):
                for rect, lines, ids in safe_views((1920, 1080), signs, unknown, range(14), 3, zoom):
                    self.assertFalse(any(intersects(rect, pad(b, MARGIN)) for b in unknown))
                    self.assertEqual(ids, [i for i,s in enumerate(signs) if intersects(rect, s[1:])])
                    self.assertTrue(all(contains(rect, signs[i][1:]) for i in ids))
                    self.assertEqual(len(lines), len(ids))

    def test_ro_training_rejected(self):
        with self.assertRaises(ValueError):
            list(sources(Path("/"), ["RO"]))
        self.assertEqual(identity("ID", "/camera/20261209/input", 1796774400)[0], ("ID","folder","20261209"))

    def test_training_proposal_retains_evidence(self):
        regions = []
        union(regions, [dict(box=[10, 20, 50, 60], score=.08)], "rc4")
        union(regions, [dict(box=[11, 21, 51, 61], score=.65),
                        dict(box=[100, 100, 150, 150], score=.14)], "early")
        self.assertEqual(len(regions), 2)
        self.assertEqual(regions[0]["scores"], {"rc4":.08,"early":.65})


if __name__ == "__main__":
    unittest.main()
