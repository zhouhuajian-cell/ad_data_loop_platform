import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import os

import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from bump_router import Router
from bump_stream import configure, resize_batch, enable_installed_router
from compare_bump_replay import router_gate
from road_evidence import viable


class RouterTest(unittest.TestCase):
    @patch.dict(os.environ, {"PERCEPTION_SOCKET": "/run/example/new.sock"}, clear=True)
    @patch.object(Path, "is_file", return_value=True)
    @patch.object(Path, "is_socket", return_value=True)
    def test_standalone_job_enables_installed_router(self, sock, installed):
        cfg = dict(mode="object", labels=["减速带"], directory="/data", stride=1,
                   reuse_tags=False, expand=True)
        reused = dict(cfg, reuse_tags=True)
        enable_installed_router(reused)
        self.assertTrue(reused["fusion_preview"] and reused["road_evidence"])
        for change in (dict(stride=10), dict(per_second=True),
                       dict(expand=False), dict(labels=["锥桶"])):
            other = dict(cfg, **change)
            enable_installed_router(other)
            self.assertNotIn("fusion_preview", other)
        enable_installed_router(cfg)
        self.assertTrue(cfg["fusion_preview"] and cfg["road_evidence"])
        self.assertEqual(os.environ["PERCEPTION_SOCKET"], "/run/example/new.sock")

    def setUp(self):
        self.router = Router.__new__(Router)
        self.router.last = None
        self.router.prior = {}
        self.regions = [((1, 2, 3, 4), Image.new("RGB", (32, 32)))]

    def select(self, index, score, source="a/v1"):
        self.router.net = Mock(return_value=torch.tensor([[score, 0.0, 0.0]]))
        return self.router.select(f"{source}/{index}/img.jpg", self.regions)

    def test_previous_can_only_request_more_verification(self):
        self.assertEqual(self.select(0, 1), (self.regions, 0))
        self.assertEqual(self.select(1, -2), (self.regions, 1))
        self.assertEqual(self.select(2, -2), ([], 0))
        self.assertEqual(self.select(3, 1), (self.regions, 0))
        self.assertEqual(self.select(4, -4), ([], 0))

    def test_discontinuities_reset_evidence(self):
        for source, index in (("a/v1", 3), ("a/v2", 2), ("b/v1", 2)):
            self.select(1, 1)
            self.assertEqual(self.select(index, -2, source), ([], 0))

    def test_invalid_model_output_forces_full_review(self):
        self.assertEqual(self.select(0, float("nan")), (self.regions, 0))

    def test_all_structural_paths_retained(self):
        empty = dict(ramp=False, wide=False, edge=False, diagonal=True)
        self.assertFalse(viable(empty))
        for key in ("ramp", "wide", "edge"):
            self.assertTrue(viable(dict(empty, **{key: True})))

    def test_resized_inputs_remain_ordered(self):
        crops = [Image.new("RGB", (47, 31), (i, i, 0)) for i in range(14)]
        batch = resize_batch(crops, (16, 16), 3)
        for crop, arr in zip(crops, batch):
            self.assertEqual(crop.resize((16, 16), 3).tobytes(), arr.tobytes())

    def test_saved_config_is_not_activation(self):
        cfg = {"bump_router": "old", "router_sha256": "old"}
        configure(cfg)
        self.assertEqual(cfg, {})

    def test_paired_gate_requires_speed_and_every_frame(self):
        report = dict(
            frames=2,
            after_fps=10,
            lost=[],
            added=[],
            changed_boxes=[],
            dropped_rows=[],
            added_rows=[],
            changed_hashes=[],
        )
        status = dict(
            config={"router_sha256": "abc"}, schedule_stats={"router_frames": 2}
        )
        router_gate(report, status)
        for change in (
            dict(lost=[1]),
            dict(changed_boxes=[0]),
            dict(after_fps=9.99),
            dict(frames=3),
            dict(changed_hashes=[1]),
        ):
            with self.assertRaises(ValueError):
                router_gate(dict(report, **change), status)
