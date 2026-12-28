import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools import ro_square_v2_replay as replay

DEFECTS = """
def detect_defects(original, delivered, obj):
    assert original.shape == delivered.shape == (10, 10, 3)
    assert obj['scene_shape'] == 'square'
    return ['edge']
"""
QC = """
from tsr_square_defects import detect_defects
def evaluate(image, obj, record, model, defects):
    assert record['reason'] == 'OK' and model == 'independent'
    assert obj['bbox'] == [1,1,9,9] and obj['source_bbox'] == [0,0,10,10]
    assert obj['rc10m_check']['matched'] and obj['material'].endswith('.png')
    return dict(location='wide', semantic='unverified', decision='review_defect',
                defects=defects, class_id=2, confidence=.8, iou=.6)
"""


class Replay(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "square-v2.json"
        self.source = [
            dict(
                index=i, primary=True, shape="square", sha="a" * 64, box=[0, 0, 10, 10]
            )
            for i in range(50)
        ]
        self.refs = [
            dict(
                s,
                asset=f"{a}.png" if a else "ro_road_sign_f06.png",
                attempt=a,
                stage="jpeg",
                bbox=[1, 1, 9, 9],
                jpeg_sha="b" * 64,
                rc10m=True,
                conf=0.95,
                iou=0.8,
            )
            for s in self.source
            for a in range(5)
        ]
        (self.root / "replay570.json").write_text(json.dumps(self.source))
        (self.root / "multi-platform.json").write_text(json.dumps(self.refs))
        self.enterContext(
            patch.object(
                Path,
                "read_text",
                side_effect=lambda path, **kw: (
                    DEFECTS if path.stem == replay.MODULES[0] else QC
                ),
                autospec=True,
            )
        )
        self.ssh = self.enterContext(patch.object(replay.subprocess, "run"))

    def test_transport(self):
        def simulate(args, input, **kw):
            n = int(args[-1].split("read(")[1].split(")")[0])
            ns = {"__name__": "__main__"}
            exec(input[:n], ns)
            payload = json.loads(input[n:])
            self.assertEqual(list(payload["sources"].values()), [DEFECTS, QC])
            self.assertEqual(len(payload["jobs"]), 250)
            rows = [
                dict(
                    {k: r[k] for k in replay.KEYS},
                    status="passed",
                    pixel=True,
                    square_qc=dict(
                        location="original",
                        semantic="unverified",
                        decision="original_pass",
                        defects=[],
                        class_id=None,
                        confidence=None,
                        iou=None,
                    ),
                )
                for r in self.refs
            ]
            return SimpleNamespace(
                stdout=b"\n".join(json.dumps(r).encode() for r in rows)
            )

        self.ssh.side_effect = simulate
        replay.main(self.root)
        data = self.out.read_bytes()
        self.assertEqual(len(json.loads(data)), 250)
        with self.assertRaises(FileExistsError):
            replay.main(self.root)
        self.assertEqual(data, self.out.read_bytes())
        self.ssh.assert_called_once()

    def test_incomplete(self):
        self.ssh.return_value.stdout = b""
        with self.assertRaises(ValueError):
            replay.main(self.root)
        self.assertFalse(self.out.exists())

    def test_trial(self):
        import cv2
        import numpy as np

        img = np.zeros((10, 10, 3), np.uint8)
        path = self.root / "original.png"
        path.write_bytes(cv2.imencode(".png", img)[1].tobytes())
        ref = self.refs[0]
        ref["sha"] = hashlib.sha256(path.read_bytes()).hexdigest()
        raw = cv2.imencode(".jpg", img + 80, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
        ref["jpeg_sha"] = hashlib.sha256(raw).hexdigest()
        job = dict(ref, ref=ref, path=str(path), all_boxes=[ref["box"]])
        ns = {"__name__": "__main__"}
        here = Path(replay.__file__)
        exec(
            here.with_name("ro_jpeg_model.py").read_bytes() + b"\n" + here.read_bytes(),
            ns,
        )
        ns["material_path"] = lambda root, name: path
        engine = SimpleNamespace(
            check_frame=lambda *args: (
                "passed",
                [dict(reason="OK", pixel_check=dict(passed=True))],
            )
        )
        with patch.dict(
            sys.modules,
            tsr_engine=engine,
            tsr_sign_render=SimpleNamespace(
                render_sign=lambda *a, **kw: (
                    img + 80,
                    dict(ok=True, bbox=[1, 1, 9, 9], blend_bbox=[0, 0, 10, 10]),
                )
            ),
            tsr_shape_guard=SimpleNamespace(protect_neighbors=lambda mask, *a: mask),
        ):
            ns["load_modules"](dict(zip(replay.MODULES, [DEFECTS, QC])))
            row = ns["replay"](job, "independent")
            replay.validate(row, ref)
            self.assertEqual(row["square_qc"]["defects"], ["edge"])
            self.assertTrue(row["pixel"] and row["rc10m"])
            self.assertEqual(row["status"], "passed")
            for key in replay.KEYS:
                with self.assertRaises(ValueError):
                    replay.validate(dict(row, **{key: None}), ref)
            ref["jpeg_sha"] = "bad"
            with self.assertRaisesRegex(ValueError, "JPEG"):
                ns["replay"](job, None)
            job["sha"] = "bad"
            with self.assertRaisesRegex(ValueError, "original SHA"):
                ns["replay"](job, None)
