import unittest

from tools.train_square_qc3 import crop_rect, labels_in, partition


class SquareTrainingTest(unittest.TestCase):
    def test_sources(self):
        row = dict(country="AT", split="train", path="collection/img.jpg")
        self.assertEqual(partition(row, "a", set()), "val")
        row.update(country="DE")
        self.assertEqual(partition(row, "a", set()), "train")
        self.assertIsNone(partition(row, "a", {"a"}))
        for change in [
            dict(country="RO"),
            dict(split="val"),
            dict(path="20260916/foo"),
        ]:
            self.assertIsNone(partition(dict(row, **change), "a", set()))

    def test_margins_and_border(self):
        box = (500, 300, 100, 80)
        self.assertEqual(crop_rect(box, 0.35, 1000, 600), (415, 215, 170, 170))
        self.assertEqual(crop_rect(box, 1.5, 1000, 600), (300, 100, 400, 400))
        self.assertEqual(crop_rect((20, 90, 40, 20), 1.5, 200, 100), (0, 0, 100, 100))

    def test_neighbor_and_negative(self):
        boxes = [(4, 100, 100, 20, 30), (2, 130, 130, 10, 10)]
        lines = labels_in((50, 50, 100, 100), boxes)
        self.assertEqual([l.split()[0] for l in lines], ["4", "2"])
        self.assertEqual(list(map(float, lines[0].split()[1:])), [0.5, 0.5, 0.2, 0.3])
        self.assertIsNone(labels_in((50, 50, 80, 80), boxes))
        self.assertEqual(labels_in((0, 0, 90, 90), boxes), [])
