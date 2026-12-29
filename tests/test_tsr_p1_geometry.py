import json
import unittest

import cv2
import numpy as np

from tools.tsr_p1_geometry import propose


class GeometryTest(unittest.TestCase):
    def setUp(self):
        self.im = np.full((240, 360, 3), 50, np.uint8)
        self.box = [149, 69, 253, 173]

    def check(self, shape, box, expected):
        before = self.im.copy()
        result = propose(self.im, box)
        self.assertIsNotNone(result)
        self.assertEqual(result['shape'], shape)
        np.testing.assert_allclose(result['box'], expected, atol=2)
        points = np.array(result['points'])
        self.assertTrue(np.any(abs(points - np.round(points)) > .01))
        self.assertGreater(cv2.contourArea(points.astype('f'), oriented=True), 0)
        self.assertTrue(0 < result['confidence'] <= 1)
        json.dumps(result, allow_nan=False)
        np.testing.assert_array_equal(self.im, before)

    def test_ellipse(self):
        cv2.ellipse(self.im, (200, 120), (49, 45), 10, 0, 360, (0, 0, 240), -1)
        cv2.circle(self.im, (200, 120), 35, (240,)*3, -1)
        self.check('circle', self.box, [151, 75, 250, 166])

    def test_triangle(self):
        cv2.fillConvexPoly(self.im, np.array([[200, 77], [250, 164], [150, 164]]), (230,)*3)
        self.check('triangle', [149, 76, 252, 166], [150, 77, 251, 165])

    def test_perspective(self):
        pts = [[151, 75], [248, 70], [251, 167], [154, 169]]
        cv2.fillConvexPoly(self.im, np.array(pts), (235, 30, 0))
        self.check('square', self.box, [151, 70, 252, 170])

    def test_no_support(self):
        self.assertIsNone(propose(self.im, self.box))
        cv2.ellipse(self.im, (200, 120), (50, 30), 0, 0, 360, (240,)*3, -1)
        self.assertIsNone(propose(self.im, [150, 90, 251, 151]))

    def test_missing_sector(self):
        cv2.circle(self.im, (200, 120), 50, (240,)*3, -1)
        self.im[:110, 210:] = 50
        self.assertIsNone(propose(self.im, self.box))

    def test_diamond(self):
        cv2.fillConvexPoly(self.im, np.array([[150,120],[200,70],[250,120],[200,170]]), (240,)*3)
        self.assertIsNone(propose(self.im, self.box))

    def test_small(self):
        cv2.circle(self.im, (200, 120), 14, (235, 0, 0), -1)
        self.check('circle', [185, 105, 216, 136], [186, 106, 215, 135])

    def test_octagon(self):
        a = (np.arange(8)+.5)*np.pi/4
        pts = [200, 120]+52*np.stack([np.cos(a), np.sin(a)], 1)
        cv2.fillConvexPoly(self.im, np.rint(pts).astype('i'), (0, 0, 255))
        self.assertIsNone(propose(self.im, self.box))
