import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_reference_rank import recording_key, rerank, search_frame


class ReferenceRank(unittest.TestCase):
    def test_scene_alone_cannot_pass(self):
        self.assertIsNone(rerank([.9], None, 4, -.5))
        self.assertIsNone(rerank([.9], None, 1, 2))
        self.assertIsNone(rerank([.6], "localized", 4, 2))
        self.assertEqual(rerank([.9], None, 4, 2).evidence, "semantic_review")

    def test_local_match_and_batch_bound(self):
        sizes = []

        def embed(batch):
            sizes.append(len(batch))
            return [[1, 0] if im.width < 30 else [0, 1] for im in batch]

        im = Image.new("RGB", (200, 100))
        result = search_frame(im, [[0, 0, 15, 15, .8, 1]] * 15,
                              embed, [3, 0], "localized", 0, 0)
        self.assertEqual(result.region, 6)
        self.assertEqual(result.similarity, 1)
        self.assertEqual(sizes, [8, 8, 2])

    def test_invalid_scores(self):
        for values in ([], [np.nan], [[.9]]):
            with self.assertRaises(ValueError):
                rerank(values, None, 4, 2)

    def test_cross_camera(self):
        self.assertEqual(recording_key("2M_20260701_235959_003.avi"),
                         recording_key("8M_20260701_235959_003_000050.jpg"))
        with self.assertRaises(ValueError):
            recording_key("unknown.jpg")
