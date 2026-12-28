import unittest
from unittest.mock import patch
from pathlib import Path

from tools import ro_jpeg_model as model
from tools import ro_shape_render as render
from tools import rc10m_infer as rc


class ReplayTests(unittest.TestCase):
    def test_pins_and_assets(self):
        self.assertEqual(
            (model.WEIGHT, model.POLICY, model.ARM), (rc.WEIGHT, rc.POLICY, rc.ARM)
        )
        self.assertEqual(model.ASSETS, render.ASSETS)
        row = dict(all_boxes=[[1], [1], [2]])
        self.assertEqual(model.neighbors(row, [1]), [[1], [2]])

    def test_same_detection_must_pass_both_thresholds(self):
        def evaluate(*pairs):
            hits = [dict(score=c, box=[i]) for c, i in pairs]
            return model.match(hits, [], lambda target, box: box[0] / 100)

        self.assertTrue(evaluate((0.89, 50))["rc10m"])
        result = evaluate((0.99, 49), (0.88, 90))
        self.assertFalse(result["rc10m"])
        self.assertEqual(result["conf"], 0.88)
        self.assertFalse(evaluate()["rc10m"])

    def test_incomplete_cohort_stops_before_ssh(self):
        with patch.object(Path, "read_bytes", return_value=b'[{"primary":false}]'):
            with self.assertRaises(ValueError):
                model.local(Path("."))

    def test_platform_uses_jpeg_sha_bgr_and_max_iou(self):
        import hashlib
        import io
        import sys
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        from PIL import Image

        with patch.dict(
            sys.modules,
            rc10m_infer=rc,
        ):
            from tools.rc10m_loop import verify_render

        buf = io.BytesIO()
        Image.new("RGB", (8, 8), (240, 0, 0)).save(buf, "JPEG")
        raw = buf.getvalue()

        def predict(frame, sha):
            self.assertEqual(sha, hashlib.sha256(raw).hexdigest())
            self.assertGreater(frame[0, 0, 2], 230)
            self.assertLess(frame[0, 0, 0], 10)
            return [dict(box=[51], score=0.99), dict(box=[90], score=0.88)]

        with patch.dict(
            sys.modules, quality_contract=SimpleNamespace(iou=lambda a, b: b[0] / 100)
        ), patch.object(
            model.os, "memfd_create", create=True, return_value=42
        ), patch.object(
            model.os, "fdopen", return_value=MagicMock()
        ), patch.object(
            Path, "read_bytes", return_value=raw
        ):
            result = model.platform_check(raw, [1.1], predict, verify_render)
        self.assertEqual(result["iou"], 0.90)
        self.assertEqual(result["conf"], 0.88)
        self.assertFalse(result["rc10m"])
