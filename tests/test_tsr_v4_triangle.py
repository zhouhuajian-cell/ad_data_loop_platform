from pathlib import Path
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from tsr_v4_triangle import protect


class TriangleGuard(unittest.TestCase):
    def setUp(self):
        self.image = np.full((140, 160, 3), 50, np.uint8)
        self.hit = dict(box=[30, 20, 130, 120], tsr_class="warning")
        self.tight = [36, 27, 123, 115]

    def test_protect_tips_for_upright_and_inverted_signs(self):
        for pts in ([(78, 20), (30, 119), (129, 119)],
                    [(30, 20), (129, 20), (79, 119)]):
            for color in ((0, 0, 200), (0, 187, 222), (240, 240, 240)):
                image = self.image.copy()
                cv2.polylines(image, [np.array(pts, np.int32)], True, color, 6)
                before = image.copy()
                for label in ("warning", "prohibition", "guide"):
                    hit = dict(self.hit, tsr_class=label)
                    box = protect(image, hit, self.tight)
                    self.assertEqual(box, [30, 20, 130, 120])
                    self.assertIsNot(box, hit["box"])
                np.testing.assert_array_equal(before, image)

    def test_unknown_warning_and_explicit_shape_keep_original(self):
        self.assertEqual(protect(self.image, self.hit, self.tight), self.hit["box"])
        explicit = dict(self.hit, shape="TRIANGLE", tsr_class="guide")
        self.assertEqual(protect(self.image, explicit, self.tight), explicit["box"])
        # A small internal glyph is not evidence of a rectangular outer panel.
        self.image[42:78, 60:95] = 255
        self.assertEqual(protect(self.image, self.hit, self.tight), self.hit["box"])

    def test_half_frame_regression_and_tiny_sign(self):
        hit = dict(self.hit, tsr_class="prohibition")
        for box in ([80, 20, 130, 120], [30, 20, 130, 70]):
            self.assertEqual(protect(self.image, hit, box), hit["box"])
        tiny = dict(self.hit, box=[1, 1, 16, 16])
        self.assertEqual(protect(self.image, tiny, [2, 1, 15, 16]), tiny["box"])

    def test_non_triangular_refinements_survive(self):
        for kind in ("circle", "square", "diamond"):
            image = self.image.copy()
            if kind == "circle":
                cv2.circle(image, (80, 70), 49, (255, 0, 0), -1)
            elif kind == "square":
                image[20:120, 30:130] = (0, 0, 240)
            else:
                corners = np.array([(80, 20), (129, 70), (80, 119), (30, 70)])
                cv2.fillConvexPoly(image, corners, (5, 180, 225))
            with self.subTest(kind=kind):
                self.assertEqual(protect(image, self.hit, self.tight), self.tight)
        self.assertEqual(protect(self.image, dict(self.hit, tsr_class="guide"), self.tight),
                         self.tight)


if __name__ == "__main__":
    unittest.main()
