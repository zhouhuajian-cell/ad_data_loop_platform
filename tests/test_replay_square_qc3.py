import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from tools import replay_square_qc3 as qc


class ReplayTest(unittest.TestCase):
    def test_fixed(self):
        path = Path(__file__).resolve()
        net = NS(
            task="detect",
            names=dict(enumerate(qc.NAMES)),
            ckpt_path=path,
            predictor=NS(device="cuda:0", args=NS(imgsz=960)),
            predict=Mock(),
        )
        model = qc.FixedModel(net, path)
        model(None, conf=0.35, verbose=False)
        self.assertEqual(net.predict.call_args.kwargs["imgsz"], 960)
        net.predictor.args.imgsz = 1280
        model.predict(None, conf=0.35, verbose=False, imgsz=1280)
        self.assertEqual(net.predict.call_args.kwargs["device"], 0)
        net.names[0] = "wrong"
        with self.assertRaises(ValueError):
            qc.FixedModel(net, path)

    def test_bind(self):
        modules = {k: NS() for k in ("auto_qc", "quality_contract", "tsr_engine")}
        with patch.dict(sys.modules, modules):
            model = object()
            qc.bind(model, qc.identity(qc.BEST, "a" * 64))
            for mod in modules.values():
                self.assertIs(mod._get_model("old"), model)

    def test_guards(self):
        with self.assertRaises(ValueError):
            qc.identity("/tmp/other.pt", "a" * 64)
        with self.assertRaises(ValueError):
            qc.identity(qc.BEST, "invalid")
        with self.assertRaises(RuntimeError):
            qc.evidence(dict(reason="no_matching_detection", context_error="GPU"))
        with self.assertRaises(ValueError):
            qc.main(Path("."), qc.BASE, "a" * 64, "../outside.json")

    def test_stdin_trial(self):
        import cv2
        import numpy as np
        from tools import tsr_square_qc

        scope = {"__name__": "__main__"}
        exec(qc.source(), scope)
        box = [8, 8, 40, 40]
        image = np.zeros((48, 48, 3), np.uint8)
        changed = image.copy()
        changed[8:40, 8:40] = 255
        hit = dict(class_id=3, confidence=0.9, iou=0.8)
        contract = NS(qc_check=Mock(return_value=(False, {})))

        def check(a, b, objects):
            if a is b:
                self.assertTrue(contract.qc_check()[0])
                return "unchecked", [
                    dict(
                        status="unchecked",
                        reason="no_matching_detection",
                        pixel_check=dict(passed=True),
                    )
                ]
            self.assertFalse(contract.qc_check()[0])
            return "passed", [
                dict(
                    status="passed",
                    reason="OK",
                    pixel_check=dict(passed=True),
                    full_frame_check=hit,
                    model_check=dict(hit, iou=0.2),
                )
            ]

        modules = dict(
            tsr_square_qc=tsr_square_qc,
            quality_contract=contract,
            tsr_square_defects=NS(detect_defects=lambda *args: []),
            tsr_engine=NS(check_frame=check),
            tsr_sign_render=NS(
                render_sign=lambda *args, **kw: (changed, dict(ok=True, bbox=box))
            ),
            tsr_shape_guard=NS(protect_neighbors=lambda mask, *args: mask),
        )
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, modules):
            path = Path(tmp) / "mock.png"
            data = cv2.imencode(".png", image)[1].tobytes()
            path.write_bytes(data)
            scope["material_path"] = lambda *args: path
            sha = hashlib.sha256(data).hexdigest()
            jpeg = cv2.imencode(".jpg", changed, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
            ref = dict(
                index=1,
                sha=sha,
                box=box,
                bbox=box,
                asset="mock.png",
                attempt=1,
                jpeg_sha=hashlib.sha256(jpeg).hexdigest(),
                rc10m=False,
                conf=None,
                iou=0,
                pixel=True,
            )
            job = dict(path=str(path), sha=sha, box=box, all_boxes=[box], ref=ref)
            model = NS(predict=lambda *args, **kwargs: [NS(boxes=[])])
            row = scope["paired"](job, model)
            info = qc.identity(qc.BASE, "a" * 64)
            qc.check_row(dict(row, model=info), ref, info)
            self.assertEqual(row["original"]["location"], "missing")
            self.assertEqual(row["model_check"]["iou"], 0.2)
            self.assertEqual(row["full_frame_check"], hit)
            self.assertEqual(row["square_qc"]["class_id"], 3)
            ref["jpeg_sha"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "JPEG mismatch"):
                scope["paired"](job, model)
