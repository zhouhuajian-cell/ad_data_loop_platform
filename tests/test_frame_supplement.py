import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_supplement import filter_rows


class SupplementTest(unittest.TestCase):
    def setUp(self):
        self.photo = Image.new("RGB", (200, 100))
        self.hit = dict(box=[0, 0, 90, 50], priority=False, attribute_margin=.025)
        mock = patch("frame_zero_shot.visual_check")
        self.check = mock.start()
        self.addCleanup(mock.stop)

    def run_filter(self, margins, description="a low obstacle", **overrides):
        self.check.side_effect = margins
        rows = [[dict(self.hit, **overrides)]]
        filter_rows([self.photo], rows, description, None)
        return rows[0]

    def test_strong_candidate_does_not_need_extra_inference(self):
        self.assertTrue(self.run_filter([], priority=True))
        self.check.assert_not_called()

    def test_weak_context_cannot_bypass(self):
        self.assertFalse(self.run_filter([-2, -.5], priority=True, weak_context=True))

    def test_context_rescue(self):
        row = self.run_filter([-.3, 1.6])
        self.assertEqual(row[0]["secondary_margin"], 1.6)
        self.assertFalse(row[0]["priority"])
        self.assertEqual(row[0]["box"], self.hit["box"])

    def test_no_rescue_without_attribute(self):
        self.assertFalse(self.run_filter([-.3], attribute_margin=0))

    def test_end_on_pose_requires_extra_evidence(self):
        for score in (-1, .2, 1.5):
            row = self.run_filter([2, score], "a fallen scooter", box=[0, 0, 40, 80])
            self.assertEqual(bool(row), score>=1)

    def test_no_fixed_class_list(self):
        for label in ("a toppled crate", "a person holding a guitar"):
            self.assertTrue(self.run_filter([2], label))
            self.assertIn(label, self.check.call_args.args[2])
