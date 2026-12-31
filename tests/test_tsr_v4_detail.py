from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from tsr_v4_detail import supplement, VERSION


def hit(box, score=.8, category="warning"):
    return dict(box=box, score=score, detection=score, tsr_class=category,
                source="tsr_sign_global_v3.pt", model_sha256="pinned", expanded=False)


class Detail(unittest.TestCase):
    def setUp(self):
        self.image = np.zeros((500, 1000, 3), dtype=np.uint8)

    def test_serial_calls_and_seam(self):
        # Deliberately vary the two views of one sign to test global score ordering.
        self.image[40, 0] = [5, 4, 3]
        self.image[40, 440] = [7, 6, 5]
        calls = []
        left = hit([490, 140, 512, 163], .65, "guide")
        right = hit([51, 141, 73, 164], .9)

        def predict(tile):
            self.assertEqual(tile.shape, (330, 560, 3))
            self.assertTrue(tile.flags.c_contiguous)
            calls.append(tile[0, 0].tolist())
            if len(calls) == 1:
                yield left
                calls.append("first complete")
            else:
                self.assertEqual(calls[-2], "first complete")
                yield right

        row, = supplement(self.image, [], predict)
        self.assertEqual(calls, [[5, 4, 3], "first complete", [7, 6, 5]])
        self.assertEqual(row["box"], [491, 181, 513, 204])
        self.assertEqual(row["detail_view"], [440, 40, 1000, 370])
        self.assertEqual(row["detail_version"], VERSION)
        self.assertTrue(row["detail"])
        self.assertFalse(row["expanded"])
        self.assertEqual(row["model_sha256"], "pinned")
        self.assertEqual(row["source"], right["source"])
        self.assertEqual(row["score"], .9)
        self.assertEqual(right["box"], [51, 141, 73, 164])

    def test_primary_always_wins_even_when_detail_has_higher_score(self):
        primary = hit([90, 150, 126, 186], .36)
        views = iter([[hit([100, 120, 112, 132], .99),  # contained
                       hit([92, 110, 127, 145], .98, "guide"),  # different class
                       hit([130, 110, 147, 130], .5)], []])  # independent neighbor
        additions = supplement(self.image, [primary], lambda _: next(views))
        self.assertEqual([h["box"] for h in additions], [[130, 150, 147, 170]])
        self.assertEqual(primary, hit([90, 150, 126, 186], .36))

    def test_exclude_clipped_large_tiny_low_score_and_signals(self):
        bad = [[-1, 25, 18, 44], [540, 25, 560, 45], [12, 1, 28, 19],
               [12, 310, 29, 331], [25, 60, 125, 160], [20, 40, 27, 47],
               [30, 30, 80, 40], [22, 33, 11, 21]]
        items = [hit(box) for box in bad] + [hit([90, 90, 109, 115], score)
                                            for score in [.49, float("nan"), 1.1]]
        items.append(hit([130, 150, 148, 170], .89, "signal"))
        self.assertEqual(supplement(self.image, [], lambda _: items), [])

    def test_disable_and_fail_closed(self):
        def error(_):
            raise RuntimeError("detector unavailable")
        self.assertEqual(supplement(self.image, [], error, 1), [])
        with self.assertRaises(RuntimeError):
            supplement(self.image, [], error)
        with self.assertRaises(ValueError):
            supplement(self.image, [], error, .2)
        with self.assertRaises(ValueError):
            supplement(self.image, [], lambda _: [dict(hit([12, 18, 40, 56]), expanded=True)])


if __name__ == "__main__":
    unittest.main()
