import unittest

import cv2
import numpy as np

from tools.ro_shape_fit import fit


class ShapeTests(unittest.TestCase):
    def setUp(self):
        self.image = np.zeros((160, 160, 3), np.uint8)
        self.color = (30, 60, 255)
        self.box = [30, 30, 130, 130]

    def test_standard(self):
        cv2.circle(self.image, (80, 80), 49, self.color, -1)
        self.assertEqual(fit(self.image, self.box)["shape"], "circle")
        cv2.rectangle(self.image, (30, 30), (129, 129), self.color, -1)
        self.assertEqual(fit(self.image, self.box)["shape"], "square")
        self.image.fill(0)
        cv2.fillConvexPoly(self.image, np.array([(80, 30), (129, 119), (30, 119)]), self.color)
        self.assertEqual(fit(self.image, [30, 30, 130, 120])["shape"], "triangle")

    def test_rejections(self):
        for box in (self.box, [30, 30, 50, 50], [0, 0, 100, 100]):
            self.assertEqual(fit(self.image, box)["loose"], "unknown")
        cv2.ellipse(self.image, (80, 80), (40, 49), 0, 0, 360, self.color, -1)
        self.assertEqual(fit(self.image, self.box)["shape"], "unknown")
        for points in ([(80, 30), (130, 80), (80, 130), (30, 80)],
                       [(30, 30), (130, 30), (80, 130)],
                       [(60, 30), (100, 30), (130, 60), (130, 100),
                        (100, 130), (60, 130), (30, 100), (30, 60)]):
            self.image.fill(0)
            cv2.fillConvexPoly(self.image, np.array(points), self.color)
            self.assertEqual(fit(self.image, self.box)["loose"], "unknown")
