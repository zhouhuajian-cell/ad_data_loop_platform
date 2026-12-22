import unittest
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_fusion import Fusion
from perception_schedule import (
    batches,
    striped_hump,
    hazard_regions,
    hollow,
    distant_proposals,
    road_reference,
)


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.im = Image.new("RGB", (160, 120))
        self.engine = Fusion({"轮胎": "tire"})
        self.engine.reference = None
        self.engine.merge = Mock()
        detector = Mock()
        boxes = SimpleNamespace(data=SimpleNamespace(cpu=lambda: np.empty((0, 6))))
        detector.predict.side_effect = lambda batch, **kw: [SimpleNamespace(boxes=boxes)] * len(batch)
        self.engine.matcher = SimpleNamespace(
            cfg={"confidence": 0.35},
            detector=detector,
            device="cpu",
            contrast=True,
            names=["锥桶", "轮胎"],
        )

    def test_no_rank_only_admission_or_frame_loss(self):
        for _ in range(12):
            self.assertEqual(self.engine.schedule([self.im] * 6, [True] * 6), [[]] * 6)
        self.assertEqual(self.engine.merge.call_count, 2)
        self.assertEqual(self.engine.stats["budget_skips"], 70)
        self.assertEqual(self.engine.matcher.detector.predict.call_count, 12)

    def test_unranked_and_empty(self):
        self.assertEqual(self.engine.schedule([], []), [])
        self.assertEqual(self.engine.schedule([self.im], [False]), [[]])
        self.engine.merge.assert_not_called()
        with self.assertRaises(ValueError):
            self.engine.schedule([self.im], [])
        self.engine.matcher.detector.predict.side_effect = lambda *a, **kw: []
        with self.assertRaises(ValueError):
            self.engine.schedule([self.im], [True])

    def test_blank(self):
        self.assertEqual(hazard_regions(self.im), [])
        self.assertFalse(striped_hump(self.im))
        self.assertEqual(list(map(len, batches(list(range(25))))), [12, 12, 1])

    def test_hough_output_layout(self):
        lines = np.array([[x, 10, x + 30, 25] for x in (30, 130, 230)], dtype=np.int32)
        for arr in (lines, lines[:, None, :]):
            with patch("cv2.HoughLinesP", return_value=arr):
                self.assertTrue(striped_hump(Image.new("RGB", (320, 240), "yellow")))

    def test_hollow_evidence_is_required(self):
        from PIL import ImageDraw

        panel = Image.new("RGB", (24, 24), "red")
        self.assertFalse(hollow(panel, (0, 0, 24, 24)))
        ImageDraw.Draw(panel).rectangle((8, 8, 16, 16), fill="white")
        self.assertTrue(hollow(panel, (0, 0, 24, 24)))

    def test_known_reference_route(self):
        matcher = SimpleNamespace(names=["锥桶", "三角警示牌"], cls=1)
        self.assertEqual(road_reference(matcher), "三角警示牌")
        matcher.cls = 0
        self.assertIsNone(road_reference(matcher))

    def test_detail_coordinates_and_score_floor(self):
        from collections import Counter

        m = self.engine.matcher
        data = np.array([[3, 5, 23, 34, 0.8, 1], [30, 2, 52, 21, 0.32, 1]])
        m.detector.predict.side_effect = None
        m.detector.predict.return_value = [
            SimpleNamespace(boxes=SimpleNamespace(data=SimpleNamespace(cpu=lambda: data)))
        ]
        result = distant_proposals(m, [self.im], [[[1, 1, 11, 11, 0.26, 1]]], False, {"轮胎"}, Counter())
        self.assertEqual(result[0], [[29, 50, 49, 79, 0.8, 1]])

    def test_road_reference_similarity_gate(self):
        m = self.engine.matcher
        m.cfg.update(similarity=0.72)
        m.names.append("三角警示牌")
        m.cls = 2
        m.reference = np.array([1.0])
        m.text = m.contrast = np.ones((3, 1))
        self.engine.reference = np.ones((3, 1))

        def propose(m, images, rows, labels, stats):
            rows[0].append(dict(box=[30, 30, 55, 55]))

        class Low:
            def __matmul__(self, key):
                return self

            def cpu(self):
                return self

            def numpy(self):
                return np.array([0.71, 0.70])

        with patch("perception_schedule.road_checks", side_effect=propose), patch(
            "perception_schedule.encode", return_value=Low()
        ):
            self.assertEqual(self.engine.schedule([self.im], [True]), [[]])
            self.engine.merge.assert_not_called()
