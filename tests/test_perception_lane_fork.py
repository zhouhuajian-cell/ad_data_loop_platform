import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from perception_lane_fork import ForkDetector, semantic_support
from lane_net import proposals


class LaneForkTests(unittest.TestCase):
    def test_support_must_follow_the_stroke(self):
        prob = np.zeros((3, 270, 960), np.float32)
        prob[2, 60:70, 520] = 1
        y = np.arange(60, 70)
        self.assertEqual(semantic_support(prob, 2, y, y * 0 + 520, 1), 1)
        self.assertEqual(semantic_support(prob, 2, y, y * 0 + 500, 1), 0)
        self.assertEqual(semantic_support(prob, 1, y, y * 0 + 520, 1), 0)

    def run_scene(self, side=-1, bend=0, parallel=False, paint=True, artifact=None):
        mask = np.zeros((540, 960, 3), np.uint8)
        for y in range(260, 480):
            x = round(480 - side * (0.45 * (y - 300) + bend * (y - 300) ** 2))
            mask[y, x - 3 : x + 4] = (0, 255, 0)
            if 298 <= y <= 308 or 326 <= y <= 344 or 365 <= y <= 382:
                d = x + side * (30 if parallel else round((404 - y) * 0.55))
                mask[y, d - 3 : d + 4] = (255, 0, 255)
        gray = np.full((540, 960), 64, np.uint8)
        if paint:
            gray[mask.any(axis=2)] = 230
        for y in range(260, 480):
            x = round(480 - side * (0.45 * (y - 300) + bend * (y - 300) ** 2))
            d = x + side * round((404 - y) * 0.55)
            if artifact == "shoulder":
                gray[y, x:] = 230
            if artifact == "hatch" and mask[y, d, 0]:
                gray[y, d - 35 : d + 36] = 230
            if artifact == "continuous":
                gray[y, d - 3 : d + 4] = 230
        prob = np.zeros((3, 270, 960), np.float32)
        prob[1] = mask[216:486, :, 1] > 0
        prob[2] = mask[216:486, :, 0] > 0
        return list(proposals(gray, prob))

    def test_both_directions(self):
        for side in (-1, 1):
            for bend in (0, 0.001, -0.001):
                hits = self.run_scene(side, bend)
                self.assertEqual({h[0] for h in hits}, {side})
                self.assertTrue(0 <= hits[0][1] < hits[0][3] <= 960)

    def test_reject(self):
        self.assertFalse(self.run_scene(parallel=True))
        self.assertFalse(self.run_scene(paint=False))
        for artifact in ("shoulder", "hatch", "continuous"):
            with self.subTest(artifact=artifact):
                self.assertFalse(self.run_scene(artifact=artifact))

    def test_no_sidecars(self):
        with patch.dict("os.environ", {"UE5_LANE_FORK_WEIGHTS": ""}), patch(
            "cv2.imread", side_effect=AssertionError
        ), patch.object(Path, "is_file", side_effect=AssertionError):
            self.assertFalse(
                ForkDetector().match(
                    Image.new("RGB", (640, 360)), "/data/img_ori/1794572788.741.jpg"
                )
            )

    def test_temporal_confirmation(self):
        with TemporaryDirectory() as root, patch.dict(
            "os.environ", {"UE5_LANE_FORK_WEIGHTS": ""}
        ):
            detector = ForkDetector()
            detector.net = object()
            im = Image.new("RGB", (640, 360))
            directory = Path(root) / "img_ori"
            directory.mkdir()
            path = directory / "1794572788.741.jpg"
            im.save(directory / "1794572788.641.jpg")
            im.save(directory / "1794572788.841.jpg")

            def hit(bottom, side="left"):
                return [dict(box=[100, 150, 150, bottom], direction=side, score=0.6)]

            for other, expected in [
                ([hit(190), hit(210)], True),
                ([hit(200), hit(200)], False),
                ([hit(190), hit(210, "right")], False),
            ]:
                with patch.object(
                    detector, "source_hits", side_effect=[hit(200), *other]
                ):
                    self.assertEqual(bool(detector.match(im, path)), expected)
