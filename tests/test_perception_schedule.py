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

    def test_only_bump_uses_specialist_but_mixed_keeps_detector(self):
        self.engine.labels = {"减速带": "speed bump"}
        self.engine.matcher.names.append("减速带")
        with patch("perception_schedule.road_checks") as checks:
            self.engine.schedule([self.im], [False])
            self.engine.matcher.detector.predict.assert_not_called()
            checks.assert_called_once()
            self.engine.labels["轮胎"] = "tire"
            self.engine.schedule([self.im], [False])
            self.engine.matcher.detector.predict.assert_called_once()
        self.engine.geometry_pool.shutdown()

    def test_parallel_resize_is_pixel_exact_and_ordered(self):
        from modular_bump import prepared_batches
        proc = SimpleNamespace(do_resize=True, do_rescale=True, do_normalize=True,
                               image_mean=[.5]*3, image_std=[.5]*3, rescale_factor=1/255,
                               size={"width": 31, "height": 29}, resample=Image.Resampling.BICUBIC)
        m = SimpleNamespace(cfg={"inference_service": True}, proc=SimpleNamespace(image_processor=proc))
        rng = np.random.default_rng(5)
        crops = [Image.fromarray(rng.integers(0,256,(37,65,3),dtype=np.uint8)) for _ in range(25)]
        parts = list(prepared_batches(m, crops))
        self.assertEqual(list(map(len, parts)), [12, 12, 1])
        for source, result in zip(crops, sum(parts, [])):
            self.assertEqual(source.resize((31,29),proc.resample).tobytes(),
                             result.resize((31,29),proc.resample).tobytes())

    def test_presized_stream_keeps_batch_order_and_pixels(self):
        import torch
        from modular_bump import prepared_batches
        from perception_schedule import encode
        proc = SimpleNamespace(do_resize=True, do_rescale=True, do_normalize=True,
                               image_mean=[.5]*3, image_std=[.5]*3, rescale_factor=1/255,
                               size={"width":31,"height":29}, resample=3)
        m = self.engine.matcher
        m.cfg.update(inference_service=True,bump_stream=True,bump_router=True)
        m.proc = SimpleNamespace(image_processor=proc)
        m.model = Mock()
        m.model.get_image_features.side_effect=lambda pixel_values: torch.ones(len(pixel_values),3)
        crops = [Image.new("RGB",(31,29),(i,0,0)) for i in range(25)]
        expected = np.stack([np.asarray(im.resize((31,29),3)) for im in crops])
        with patch.object(Image.Image,"resize",side_effect=AssertionError):
            parts=list(prepared_batches(m,crops))
            self.assertEqual([len(p) for p in parts],[24,1])
            for part in parts:
                encode(m,part)
        seen=torch.cat([call.kwargs["pixel_values"] for call in m.model.get_image_features.call_args_list])
        np.testing.assert_array_equal(expected,seen.permute(0,2,3,1).numpy())

    def test_texture_prefetch_only_for_routed_video(self):
        import bump_region
        self.engine.labels={"减速带":"speed bump"}
        self.engine.matcher.cfg.update(bump_stream=True,bump_fusion=True,expand=True)
        self.im._bump_route = (12,3,0,"test")
        self.im._road_future = Mock()
        still = self.im.copy()
        still._road_future = Mock()
        with patch("perception_schedule.road_checks"),patch.object(
                bump_region,"textured_strip",return_value=True) as strip,patch(
                "frame_recall.supplement") as supplement:
            rows=self.engine.schedule([self.im,still],[False,False])
            self.addCleanup(self.engine.geometry_pool.shutdown)
            self.assertFalse(hasattr(still,"_strip_future"))
            bump_region.fuse(None,[self.im,still],rows,[False,True])
            strip.assert_called_once_with(self.im,(0,0,*self.im.size))
            self.assertEqual(supplement.call_args.args[1],[self.im])
            self.assertFalse(hasattr(self.im,"_strip_future"))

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
