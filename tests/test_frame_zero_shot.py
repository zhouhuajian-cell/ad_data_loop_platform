import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_zero_shot import Intent, rank_candidate, prioritize, supplemental, scene_scores


class ColdStart(unittest.TestCase):
    def setUp(self):
        self.person = [100, 100, 140, 190, .85, 0]
        self.scores = np.array([[.2, .21, .1]])

    def test_scene_alone_never_proves_pose_or_contact(self):
        for relation in ("on", "lateral", "holding", "wearing", "carrying"):
            args = Intent((0,), 1, relation), [], self.scores, 8, 3
            self.assertIsNone(prioritize(*args))
            self.assertFalse(supplemental(*args))

    def test_ground_relation(self):
        intent = Intent((0,), 1, "on")
        front = [50, 180, 300, 280, .7, 1]
        remote = [250, 170, 400, 250, .7, 1]
        self.assertIsNone(prioritize(intent, [self.person, remote], self.scores, 3, 2))
        self.assertEqual(prioritize(intent, [self.person, front], self.scores, 3, 2), "localized")

    def test_no_duplicate_supplement(self):
        args = Intent((0,), 1, "holding"), [self.person, [80,60,145,110,.9,1]], self.scores, 3, 2
        self.assertEqual(prioritize(*args), "localized")
        self.assertFalse(supplemental(*args))

    def test_context_only_is_review(self):
        args = Intent((0,), 1, "on"), [self.person], self.scores, 1, -.6
        self.assertIsNone(rank_candidate(*args))
        self.assertEqual(rank_candidate(*args, contacts=[[100,100,140,190]]), "context_review")

    def test_lateral_is_not_implied_by_crop(self):
        args = Intent((0,), None, "lateral"), [self.person], self.scores, 3, 1
        self.assertIsNone(rank_candidate(*args, crop_margins=[4.]))

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            prioritize(Intent((0,)), [], self.scores, np.nan, 1)
        with self.assertRaises(ValueError):
            scene_scores(np.ones((1, 4, 3)))

    def test_query_independence(self):
        raw = np.random.default_rng(10).normal(size=(15,8,5))
        np.testing.assert_allclose(scene_scores(raw)[:, 4], scene_scores(raw[:, 4:5])[:, 0])
        self.assertTrue(np.isfinite(scene_scores(np.zeros_like(raw))).all())


if __name__ == "__main__":
    unittest.main()
