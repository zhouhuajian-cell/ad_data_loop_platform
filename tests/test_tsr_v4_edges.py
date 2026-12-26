from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from tsr_v4_edges import EdgeRefiner, VERSION, fit


def scene(kind, box, color=(15, 30, 230)):
    x, y, r, b = box
    im = np.full((164, 186, 3), 48, np.uint8)
    if kind == "square":
        im[y:b, x:r] = color
    elif kind == "circle":
        cv2.circle(im, ((x+r)//2, (y+b)//2), (r-x)//2, color, -1)
    else:
        corners = np.array([[(x+r)//2, y], [x, b-1], [r-1, b-1]], dtype=np.int32)
        cv2.fillPoly(im, [corners], color)
    return im


def samples():
    for i in range(60):
        a = 40 + (i % 5) * 8
        box = [24, 25, 24+a, 25+a]
        kind = ("square", "circle", "triangle")[i % 3]
        color = (15, 30, 230) if i % 2 else (210, 52, 24)
        yield scene(kind, box, color), [box]


class SignEdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.path = Path(cls.temp.name)/"edge-v1.npz"
        cls.stats = fit(samples(), cls.path)
        cls.refiner = EdgeRefiner(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_perfect_and_jittered(self):
        self.assertEqual(self.stats, dict(version=VERSION, frames=60, boxes=60, proposals=180))
        truth = [44, 35, 124, 115]
        loose = [40, 31, 128, 119]
        tight = [48, 39, 120, 111]
        for kind in ("triangle", "circle", "square"):
            with self.subTest(kind=kind):
                im = scene(kind, truth, (17, 45, 221))
                proposals = [truth, loose, tight]
                before = np.array(proposals)
                exact, smaller, larger = self.refiner.refine(im, proposals)
                np.testing.assert_array_equal(proposals, before)
                self.assertLessEqual(max(abs(np.subtract(exact, truth))), 1)
                for new, old in ((smaller, loose), (larger, tight)):
                    self.assertLess(sum(abs(np.subtract(new, truth))), sum(abs(np.subtract(old, truth))))
                    self.assertGreaterEqual((new[2]-new[0]) / (old[2]-old[0]), .82)
                    self.assertGreaterEqual((new[3]-new[1]) / (old[3]-old[1]), .82)

    def test_no_evidence_and_tiny_targets_are_unchanged(self):
        box = [24, 16, 96, 88]
        blank = np.full((100, 110, 3), 75, np.uint8)
        low = scene("square", [28, 20, 92, 84], (50, 49, 47))
        blur = cv2.GaussianBlur(scene("square", [28, 20, 92, 84]), (61,61), 20)
        for image in (blank, low, blur):
            self.assertEqual(self.refiner.refine(image, [box]), [box])
        tiny = [35, 32, 50, 41]
        self.assertEqual(self.refiner.refine(scene("square", [34, 33, 51, 42]), [tiny]), [tiny])
        self.assertEqual(self.refiner.refine(blank, []), [])

    def test_multiple_targets_and_image_border(self):
        im = scene("square", [0, 0, 60, 60])
        im[0:60, 69:129] = [239, 88, 20]
        boxes = [[0, 0, 64, 64], [65, 0, 133, 64]]
        left, right = self.refiner.refine(im, boxes)
        self.assertEqual(left[:2], [0, 0])
        self.assertEqual(right[1], 0)
        self.assertLess(left[2], right[0])
        self.assertLessEqual(left[2], 64)

    def test_stale_model_and_empty_training_rejected(self):
        with TemporaryDirectory() as store:
            path = Path(store) / "invalid.npz"
            with self.assertRaises(ValueError):
                fit([], path)
            self.assertFalse(path.exists())
            np.savez(path, version="previous", weight=np.zeros(82))
            with self.assertRaises(ValueError):
                EdgeRefiner(path)
            np.savez(path, version=VERSION, weight=np.full(82, np.nan))
            with self.assertRaises(ValueError):
                EdgeRefiner(path)


if __name__ == "__main__":
    unittest.main()
