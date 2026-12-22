import unittest
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from road_markings import repeated_bands, chains


class MarkingEvidenceTests(unittest.TestCase):
    def test_speed_strips_require_distinct_parallel_rows(self):
        image = np.zeros((540, 960), np.uint8)
        for i in range(5):
            y = 310 + i * 16
            x = 320 - i * 12
            image[y : y + 7, x : x + 17] = 200
        self.assertFalse(repeated_bands(image))
        image = np.maximum(image, image[:, ::-1])
        self.assertTrue(repeated_bands(image))

    def test_three_dash_axis_on_either_side(self):
        for direction in (-1, 1):
            marks = [
                (300 + 15 * i, 307 + 15 * i, 500 + direction * 12 * i, 9 + 2 * i, 0.85)
                for i in range(3)
            ]
            self.assertEqual(len(list(chains(marks))), 1)
            self.assertFalse(list(chains(marks[:2])))
            marks[1] = (315, 322, 535, 12, 0.9)
            self.assertFalse(list(chains(marks)))

    def test_blank_and_broad_crossing(self):
        image = np.zeros((540, 960), np.uint8)
        self.assertFalse(repeated_bands(image))
        image[300:400:6, 100:800] = 255
        self.assertFalse(repeated_bands(image))
