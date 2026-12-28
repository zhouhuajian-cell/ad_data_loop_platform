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

    def test_multi_plan_keeps_all_square_trials_once(self):
        rows = [
            dict(
                index=i,
                sha=str(i),
                box=[1, 2, 3, 4],
                shape="square" if i < 50 else "circle",
                primary=i < 198,
            )
            for i in range(570)
        ]
        trials = [
            dict(asset=name, digest="fake", stage="pixel")
            for name in [model.ASSETS["square"], "a", "b", "c", "d"]
        ]
        plans = [
            dict(row, attempts=trials, best=2 if row["index"] < 421 else None)
            for row in rows
        ]
        jobs = model.multi_rows(rows, plans)
        self.assertEqual(len({(j["index"], j["attempt"]) for j in jobs}), 621)
        self.assertEqual(sum(j["best"] for j in jobs), 421)
        self.assertEqual(sum(j["attempt"] == 0 for j in jobs), 50)
        plans[-1]["sha"] = "wrong"
        with self.assertRaisesRegex(ValueError, "manifest mismatch"):
            model.multi_rows(rows, plans)

    def test_any_requires_joint_on_same_asset(self):
        row = dict(index=0, primary=True, shape="square", pixel=True, joint=False)
        results = [
            dict(row, best=True, asset="a", status="passed", rc10m=False),
            dict(row, best=False, asset="b", status="unchecked", rc10m=True),
        ]
        totals = model.summarize_multi(results, [row])
        self.assertEqual(totals["square_any"]["joint"], 0)
        self.assertEqual(totals["square_any"]["targets"], 1)
        self.assertEqual(totals["square_best"]["rc10m"], 0)

    def test_material_must_be_direct_child(self):
        with self.assertRaises(ValueError):
            model.material_path(Path.cwd(), "../outside.png")
