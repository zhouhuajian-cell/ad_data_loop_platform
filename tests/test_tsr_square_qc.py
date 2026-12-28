"""Offline tests using synthetic BGR arrays and fake YOLO results."""

import copy
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import numpy as np

from tools.tsr_square_qc import evaluate


def detection(box=(120, 120, 200, 200), score=.9, cid=2):
    return SimpleNamespace(xyxy=np.array([box]), conf=np.array([score]), cls=np.array([cid]))


class SquareQC(unittest.TestCase):
    def setUp(self):
        self.image = np.zeros((120, 160, 3), np.uint8)
        self.obj = dict(scene_shape="square", bbox=[50, 40, 70, 60],
                        source_bbox=[0, 0, 5, 5], rc10m_check=dict(matched=True))
        self.record = dict(status="unchecked", reason="no_matching_detection",
                           pixel_check=dict(passed=True))
        self.net = Mock()
        self.net.predict.return_value = [SimpleNamespace(boxes=[detection()])]
        self.defects = []

    def run_qc(self):
        before = copy.deepcopy((self.obj, self.record, self.defects))
        result = evaluate(self.image, self.obj, self.record, self.net, self.defects)
        self.assertEqual(before, (self.obj, self.record, self.defects))
        self.assertFalse(self.image.any())
        self.assertIsNot(result["defects"], self.defects)
        json.dumps(result, allow_nan=False)
        return result

    def test_warning(self):
        self.assertEqual(self.run_qc(), dict(location="wide", decision="review_located",
                         semantic="conflict", class_id=2, confidence=.9, iou=1., defects=[]))
        self.net.predict.assert_called_once()
        args, kwargs = self.net.predict.call_args
        self.assertEqual(args[0].shape, (320, 320, 3))
        self.assertEqual(kwargs, dict(conf=.35, verbose=False))

    def test_original(self):
        self.record.update(status="passed", reason="OK")
        self.assertEqual(self.run_qc()["decision"], "blocked")
        self.record["model_check"] = dict(class_id=4, confidence=.35, iou=.5)
        self.assertEqual(self.run_qc()["decision"], "original_pass")
        for invalid in (True, float("nan"), .349):
            self.record["model_check"]["confidence"] = invalid
            self.assertEqual(self.run_qc()["decision"], "blocked")
        self.record["model_check"]["confidence"] = .35
        self.obj.pop("rc10m_check")
        self.assertEqual(self.run_qc()["decision"], "review_missing")
        self.defects.append("edge")
        self.assertEqual(self.run_qc()["decision"], "review_defect")
        self.net.predict.assert_not_called()

    def test_blockers(self):
        self.defects.append("edge")
        original = self.record
        for patch in [dict(status="failed"), dict(pixel_check=None),
                      dict(pixel_check=dict(passed=False)), dict(pixel_check={}),
                      dict(reason="model_unavailable"), dict(status=None)]:
            self.record = dict(original, **patch)
            self.assertEqual(self.run_qc()["decision"], "blocked")
        self.record = original
        self.obj["scene_shape"] = "circle"
        self.assertEqual(self.run_qc()["location"], "blocked")
        self.net.predict.assert_not_called()

    def test_rc_and_defects(self):
        self.obj["rc10m_check"]["matched"] = False
        self.assertEqual(self.run_qc()["decision"], "review_missing")
        self.defects.append("seam")
        result = self.run_qc()
        self.assertEqual(result["decision"], "review_defect")
        self.assertEqual(result["semantic"], "conflict")

    def test_thresholds(self):
        boxes = [detection(score=.349), detection((120, 120, 159, 200))]
        self.net.predict.return_value = [SimpleNamespace(boxes=boxes)]
        self.assertEqual(self.run_qc()["location"], "missing")
        boxes.append(detection((120, 120, 160, 200), .35, 4))
        self.assertEqual(self.run_qc()["iou"], .5)
        boxes.append(detection(score=.8, cid=3))
        self.assertEqual(self.run_qc()["class_id"], 3)

    def test_clipped_callable(self):
        self.obj["bbox"] = [0, 10, 20, 30]

        def local(image, **kwargs):
            image[:] = 255
            return [SimpleNamespace(boxes=[detection((0, 320/6, 106.8, 160))])]

        self.net = local
        self.assertAlmostEqual(self.run_qc()["iou"], 1.)

    def test_unavailable(self):
        self.net.predict.return_value = [SimpleNamespace(boxes=[detection(score=np.nan)])]
        self.assertEqual(self.run_qc()["location"], "unavailable")
        self.net.predict.side_effect = RuntimeError("offline")
        self.assertEqual(self.run_qc()["location"], "unavailable")
        self.net = None
        self.assertEqual(self.run_qc()["decision"], "review_missing")
