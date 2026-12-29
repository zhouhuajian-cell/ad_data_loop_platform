import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tools.tsr_p0_manifest import make_frame
from tools.tsr_p0_routes import import_routes, consume_attempts


class Routes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "annotations").mkdir()
        self.job = "abcdef0123" * 3
        task = self.job[:10]
        self.stem = "rc10m_" + task + "_000001"
        src = self.root / "original.jpg"
        out = self.root / (self.stem + "_composed.jpg")
        for i, path in enumerate((src, out)):
            path.write_bytes(cv2.imencode(".jpg", np.full((60, 180, 3), i*100, np.uint8))[1].tobytes())
        sha, digest = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (src, out)]
        boxes = [[i, 2, i+40, 42] for i in (1, 61, 121)]
        self.frame = make_frame(dict(path=str(src), sha256=sha, width=180, height=60,
            camera="cam_test", timestamp_ms=1, hits=[dict(box=b, score=.9, usable=True,
            shape="square") for b in boxes]), "RO", self.job, "version", .4)
        self.doc = dict(version=1, review_only=True, model="QC3", cut=.75,
                        routes=dict(candidate=[], hold=[], exception=[]))
        objs, records = [], []
        for i, box in enumerate(boxes):
            obj = dict(shape="square", scene_shape="square", bbox=box, source_bbox=box,
                       detection_task=task, frame_qc="unchecked", rc10m_check=dict(matched=True),
                       square_qc=dict(decision="review_located", defects=[], semantic="ok"))
            if i < 2:
                route = ("hold", "candidate")[i]
                obj["qc3_check"] = dict(model="QC3", review_only=True, cut=.75, matched=bool(i),
                    unavailable=False, confidence=.9 if i else None, iou=.7 if i else None,
                    class_id=1 if i else None, mode="full" if i else None, route=route)
                self.doc["routes"][route].append(dict(stem=self.stem, object_index=i,
                                                       bbox=list(box), output_sha=digest))
            objs.append(obj)
            records.append(dict(object_index=i, pixel_check=dict(passed=True),
                status="unchecked" if i < 2 else "passed", reason="no_matching_detection" if i < 2 else "OK"))
        self.ann = dict(image=out.name, source_image=src.name, source_path=str(src), country="RO",
            width=180, height=60, objects=objs, detection=dict(sha=sha, stem=self.stem,
            task=task, output_sha=digest, model="version", cut=.4),
            quality=dict(status="unchecked", passed=False, objects=records))

    def load(self):
        (self.root / "qc3_routes.json").write_text(json.dumps(self.doc))
        (self.root / "annotations" / (self.stem+".json")).write_text(json.dumps(self.ann))
        return import_routes(self.root, [self.frame], "RO", self.job)

    def test_group(self):
        result = self.load()
        self.assertEqual(result["exceptions"], [])
        retry, = result["retry_frames"]
        self.assertEqual([t["usable"] for t in retry["targets"]], [True, True, False])
        self.assertTrue(self.frame["targets"][2]["usable"])
        self.assertEqual(self.load(), result)
        self.frame["completed"] = True
        self.assertEqual(self.load()["skipped"][0]["stem"], self.stem)

    def test_tampering(self):
        row = self.doc["routes"]["hold"][0]
        for item, key, value in [(row, "object_index", False), (row, "bbox", [1,2,3,4]),
                (row, "output_sha", "bad"), (self.ann, "country", "BR"),
                (self.ann["detection"], "task", "0000000000"),
                (self.ann["detection"], "sha", "0"*64), (self.ann, "source_path", "x"),
                (self.ann["objects"][0]["qc3_check"], "matched", True),
                (self.ann["quality"]["objects"][2]["pixel_check"], "passed", False)]:
            with self.subTest(key=key):
                old = item[key]
                item[key] = value
                result = self.load()
                self.assertFalse(result["retry_frames"])
                self.assertEqual(len(result["exceptions"]), 1)
                item[key] = old
        self.doc["routes"]["hold"].append(row)
        self.assertFalse(self.load()["retry_frames"])

    def test_review_and_bytes(self):
        review = self.root / ("tsr_rc10m_" + self.job[:10] + ".json")
        review.write_text(json.dumps({self.stem: dict(status="issue")}))
        self.assertFalse(self.load()["retry_frames"])
        review.write_text("{}")
        for path in (self.root / self.ann["image"], Path(self.frame["path"])):
            raw = path.read_bytes()
            path.write_bytes(raw + b"x")
            self.assertFalse(self.load()["retry_frames"])
            path.write_bytes(raw)

    def test_incomplete_and_exception(self):
        row = self.doc["routes"]["hold"].pop()
        self.assertFalse(self.load()["retry_frames"])
        self.doc["routes"]["exception"].append(row)
        self.ann["objects"][0]["qc3_check"]["route"] = "exception"
        self.assertEqual(self.load()["exceptions"][0]["reason"], "qc3_exception")

    def test_pass_and_binding(self):
        self.ann["quality"].update(status="passed", passed=True)
        self.assertEqual(self.load()["skipped"][0]["reason"], "already_passed")
        with self.assertRaises(ValueError):
            import_routes(self.root, [self.frame], "BR", self.job)
        with self.assertRaises(ValueError):
            import_routes(self.root, [self.frame], "RO", self.job + "1")

    def test_attempts(self):
        first = dict(number=1, objects=self.ann["objects"], passed=False, route="candidate")
        good = dict(frame_id="a", status="passed", attempts=[first, dict(number=2, passed=True,
                                                                       route="passed")])
        bad = dict(frame_id="b", status="failed", attempts=[first])
        error = dict(frame_id="c", status="failed", attempts=[dict(first, route="exception")])
        result = consume_attempts([good, bad, good, error])
        self.assertEqual([result[k] for k in ("frames", "attempts", "auto_rework", "rework_success",
                         "final_exceptions", "terminal_rejected")], [3,4,1,1,1,1])
        self.assertEqual(result["qc3_counts"], dict(candidate=3, hold=3, exception=0))
        self.assertEqual(len(result["audit"][0]["attempts"][0]["qc3"]), 2)
        with self.assertRaises(ValueError):
            consume_attempts([good, dict(bad, frame_id="a")])
