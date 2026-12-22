import unittest
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from road_markings import repeated_bands, chains, transverse_joint
from lane_track import advancing_fork, lateral_track
from road_markings import curb_support, curb_contrast
from PIL import Image
from validate_lane_raw import package_key, paired_packages, metrics
import json
from tempfile import TemporaryDirectory


class MarkingEvidenceTests(unittest.TestCase):
    def test_sideways_motion_is_directional(self):
        track = [
            (t, dict(direction="left", box=[400 + x, 315, 540 + x, 370], gap_slope=1.2))
            for t, x in enumerate((0, 10, 20, 33))
        ]
        self.assertTrue(lateral_track(track, 540))
        for _, item in track:
            item["direction"] = "right"
        self.assertFalse(lateral_track(track, 540))
        for _, item in track:
            l, t, r, b = item["box"]
            item["box"] = [960 - r, t, 960 - l, b]
        self.assertTrue(lateral_track(track, 540))
        track[1][1]["curb_support"] = True
        self.assertFalse(lateral_track(track, 540))

    def test_threshold_and_missing_direction(self):
        truth = {(0, i, "left") for i in range(20)}
        at_limit = metrics(truth, truth - {(0, 0, "left")})
        self.assertFalse(at_limit["above_95_pct"])
        self.assertIsNone(at_limit["by_direction"]["right"]["recall"])
        self.assertFalse(metrics(set(), set())["above_95_pct"])
        self.assertTrue(metrics(truth, truth)["above_95_pct"])
        wrong = metrics(truth, truth | {(1, 2, "right"), (1, 3, "right")})
        self.assertFalse(wrong["above_95_pct"])

    def test_camera_manifest_dedup_across_mounts(self):
        with TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "pairs.jsonl"
            manifest.write_text(
                json.dumps(r"\\server\share\20230608\BCZJ01\img_ori\0.jpg")
            )
            keys = paired_packages(manifest)
            self.assertIn(package_key("/mnt/done/20230608/bczj01"), keys)
            self.assertNotIn(package_key("/mnt/done/20230609/bczj01"), keys)

    def test_outer_arm_must_have_independent_paint(self):
        hit = dict(direction="left", box=[100, 300, 200, 400])
        prob = np.zeros((5, 270, 960), np.float32)
        prob[4, :, 160] = 0.9
        self.assertTrue(curb_support(prob, hit, (960, 540)))
        self.assertFalse(curb_support(prob[:4], hit, (960, 540)))
        prob[1, :, 170] = 0.8
        self.assertFalse(curb_support(prob, hit, (960, 540)))
        prob[:] = 0
        prob[2, :, 160] = 0.8
        self.assertTrue(curb_support(prob, hit, (960, 540)))

    def test_warm_illumination_alone_does_not_reject_paint(self):
        hit = dict(direction="left", box=[0, 0, 100, 100])
        im = Image.new("RGB", (100, 100), (220, 180, 105))
        self.assertFalse(curb_contrast(im, hit))
        im.paste((240, 240, 240), (0, 0, 50, 100))
        self.assertTrue(curb_contrast(im, hit))

    def test_joint_must_cross_candidate(self):
        gray = np.zeros((540, 960), np.uint8)
        gray[370:378, 120:840] = 210
        self.assertTrue(transverse_joint(gray, [780, 680, 1110, 820], (1920, 1080)))
        self.assertFalse(transverse_joint(gray, [390, 280, 510, 340], (960, 540)))
        self.assertFalse(
            transverse_joint(gray.T.copy(), [320, 300, 380, 450], (960, 540))
        )

    def test_partial_occlusion_requires_diverging_paint(self):
        def track(slopes, bottoms):
            return list(
                enumerate(
                    dict(gap_slope=s, box=[10, 10, 20, b])
                    for s, b in zip(slopes, bottoms)
                )
            )

        self.assertFalse(advancing_fork(track([0.26] * 4, [530, 550, 580, 620]), 1000))
        self.assertFalse(advancing_fork(track([1.3] * 4, [530, 530, 530, 530]), 1000))
        self.assertTrue(
            advancing_fork(track([1.3, 0.3, 1.5, 0.9], [530, 550, 580, 520]), 1000)
        )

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
