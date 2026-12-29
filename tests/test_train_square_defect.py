import unittest

import numpy as np

from tools import train_square_defect as defect


class DefectTest(unittest.TestCase):
    def test_paired_generation(self):
        rows = list(defect.examples([7]))
        self.assertEqual([label for _, label in rows], list(range(5)) * 8)
        self.assertEqual(rows, list(defect.examples([7])))
        x = np.array([v for v, _ in rows])
        self.assertEqual(x.shape, (40, 34))
        self.assertTrue(np.isfinite(x).all())

    def test_fit_constant_column(self):
        x = [[0, 1], [1, 1], [2, 1], [3, 1]]
        model = defect.fit(x, np.array([0, 0, 1, 1]))
        scores = defect.scores(model, x)
        self.assertTrue(scores[0] < .5 < scores[-1])

    def test_alpha_ignored(self):
        board = defect.artwork(3)
        rgba = np.dstack((board, np.full(board.shape[:2], 255, np.uint8)))
        self.assertEqual(defect.features(board, board), defect.features(rgba, board))
