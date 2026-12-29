import json
import unittest

import numpy as np

from tools.rc12_readability_fit import features, fit, metrics, predict


class ReadabilityFitTest(unittest.TestCase):
    def test_dark_and_bgr_blue_patches(self):
        images = np.zeros((2, 64, 64, 3), dtype=np.uint8)
        images[1, :, :, 0] = 255
        boxes = np.array([[0, 0, 12, 24], [0, 0, 24, 48]], dtype=float)
        x = features(images, boxes)
        self.assertEqual(x.shape, (2, 8))
        np.testing.assert_allclose(x[:, 0], np.log([12, 24]))
        np.testing.assert_allclose(x[:, 2], [0, .114], atol=1e-6)
        np.testing.assert_allclose(x[:, 3:], 0, atol=1e-6)
        with self.assertRaises(ValueError):
            features(images, np.zeros_like(boxes))

    def test_heldout_predictions_and_serialization(self):
        x = np.zeros((6, 8))
        x[:, 0] = [1, 2, 3, 7, 8, 9]
        y = np.array([1, 1, 1, 0, 0, 0])
        model = json.loads(json.dumps(fit(x, y), allow_nan=False))
        self.assertEqual(model["threshold"], .5)
        self.assertEqual(model["target"], "unreadable_proxy")
        test = np.zeros((2, 8))
        test[:, 0] = [2.5, 7.5]
        np.testing.assert_array_equal(predict(model, test), [1, 0])
        with self.assertRaises(ValueError):
            fit(x, np.zeros(6, dtype=int))

    def test_precision_and_recall_denominators(self):
        result = metrics(np.array([0, 0, 0, 1]), np.array([0, 1, 1, 1]))
        self.assertEqual(result["confusion"], [[1, 2], [0, 1]])
        positive = result["per_class"]["unreadable_proxy"]
        self.assertEqual(positive["precision"], 1 / 3)
        self.assertEqual(positive["recall"], 1)
        empty = metrics(np.array([0]), np.array([0]))
        self.assertIsNone(empty["per_class"]["unreadable_proxy"]["precision"])
