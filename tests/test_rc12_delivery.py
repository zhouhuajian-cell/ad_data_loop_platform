"""Synthetic fixtures only. No private files or network access."""
from copy import deepcopy
from io import BytesIO
import unittest
from zipfile import ZipFile

from PIL import Image

from tools import rc12_delivery as api


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.target = dict(target_id="d"*64, source_bbox=[5, 5, 15, 15], bbox=[5, 5, 16, 16],
                           shape="circle", scene_shape="circle", semantic_verified=False,
                           rc10m_check=dict(confidence=.95, cut=.89, iou=.79, matched=True),
                           visual_check=dict(accepted=True, reasons=[]))
        self.target["class"] = "speed_limit_50"
        self.d = dict(model="fixture", frame_id="a"*64, source_sha256="a"*64,
                      render_sha256="b"*64, target_id="d"*64, source_box=[5, 5, 15, 15],
                      render_box=[5, 5, 16, 16], source_matched=True, render_matched=True,
                      source_score=.99, render_score=.96, source_iou=1, render_iou=1)
        sign = dict(kind="speed_limit", value=50, unit="unknown", confidence=.8)
        self.s = dict(original=sign, rendered=sign.copy(), decision="consistent", reason="same")
        self.record = dict(quality=dict(status="passed", passed=True, rc10m=True, min_iou=.5, cut=.89),
                           input_screen=dict(reasons=[]), objects=[self.target],
                           symbol_check=dict(expected="speed_limit_50", target_id="d"*64,
                                             prediction=dict(label="speed_limit_50")))

    def verdict(self):
        return api.classify(self.d, self.s, self.record, self.target, (32, 32))

    def test_prelabel_only(self):
        self.assertEqual(self.verdict()["status"], "qualified")
        self.assertFalse(api.LIMITS["training_eligible"])
        self.assertFalse(api.LIMITS["labels_complete"])
        self.s["decision"] = "uncertain"
        self.assertEqual(self.verdict()["status"], "pending")
        self.s["decision"] = "conflict"
        self.assertEqual(self.verdict()["status"], "rejected")

    def test_changed_value_cannot_be_promoted(self):
        self.s["original"]["value"] = 40
        for decision in ("consistent", "changed_value"):
            self.s["decision"] = decision
            self.assertEqual(self.verdict()["reasons"], ["changed_value"])
            self.assertEqual(self.verdict()["status"], "pending")
        self.s["rendered"]["value"] = 60
        self.assertEqual(self.verdict()["status"], "rejected")

    def test_qc_and_missed_source(self):
        self.target["visual_check"]["accepted"] = False
        self.assertEqual(self.verdict()["status"], "rejected")
        self.d.update(source_matched=False, source_box=None, source_score=0, source_iou=0)
        self.assertIn("source_unmatched", self.verdict()["reasons"])
        self.d["source_matched"] = True
        with self.assertRaises(ValueError):
            self.verdict()

    def test_position_not_just_flag(self):
        self.d["render_box"] = [20, 20, 30, 30]
        with self.assertRaises(ValueError):
            self.verdict()
        self.d["render_iou"] = 0
        self.assertEqual(self.verdict()["status"], "rejected")
        self.d["render_box"] = [-1, 0, 10, 10]
        with self.assertRaises(ValueError):
            self.verdict()

    def test_source_revision_binding(self):
        meta = dict(frame_id="a"*64, width=32, height=32, timestamp_ms=200,
                    source_job="x", camera="fixture", path_sha256=api.sha(b"input.jpg"))
        parent = dict(target_id="d"*64, box=[5, 5, 15, 15], usable=True)
        self.record.update(frame=dict(meta, targets=[parent], path="input.jpg", sha256="a"*64,
                                      country="RO"), image_sha256="b"*64,
                           context_check=dict(decision="reworked", road_semantics_verified=False))
        label = dict(record=self.record, objects=[dict(self.target, synthetic=True)], truth=None,
                     mode="prelabel", training_eligible=False, labels_complete=False)
        evidence = dict(meta, source_parent=deepcopy(parent), source_sha256="a"*64, country="RO",
                        training_eligible=False, labels_complete=False, render_sha256="c"*64,
                        scene=dict(review_group="selected"),
                        alternate=dict(render_sha256="b"*64, synthetic=self.target, same_pixels=False))
        frame = dict(frame_id="a"*64, country="RO", object_count=1, image_sha256="b"*64)
        api.bind(frame, label, evidence, meta)
        for key, change in (("source_parent", dict(parent, target_id="f"*64)),
                            ("render_sha256", "b"*64), ("source_sha256", "f"*64)):
            with self.assertRaises(ValueError):
                api.bind(frame, label, dict(evidence, **{key: change}), meta)

    def test_duplicate_or_nonfinite_inputs(self):
        with self.assertRaises(ValueError):
            api.index([self.d, self.d], "replay")
        for data in ('{"rows":[],"rows":[]}', '{"score":NaN}'):
            with self.assertRaises(ValueError):
                api.read_json(data)

    def test_replay_coverage_and_binding(self):
        key = self.d["frame_id"]
        render = self.d["render_sha256"]
        s = dict(self.s, render_sha256=render)
        ev = dict(page=2, render_sha256="f"*64)
        api.check_identity(key, render, self.target, ev, self.d, s)
        with self.assertRaises(ValueError):
            api.check_replay({key}, {key}, set())
        with self.assertRaises(ValueError):
            api.check_replay({key}, {key, "extra"}, {key})
        for change in (dict(page=8), dict(training_eligible=True), dict(render_sha256="e"*64)):
            with self.assertRaises(ValueError):
                api.check_identity(key, render, self.target, ev, self.d, dict(s, **change))

    def test_jpeg_and_zip_readback(self):
        buf = BytesIO()
        Image.new("RGB", (32, 32), "gray").save(buf, "JPEG")
        image = buf.getvalue()
        api.jpeg(image, (32, 32), api.sha(image))
        with self.assertRaises(ValueError):
            api.jpeg(image, (32, 32), "a"*64)
        rows = [dict(frame_id=k*64, status=s) for k, s in zip("abc", api.STATUS)]
        files = {"qualified/example/source.jpg": image}
        api.compile_files(rows, files, {})
        payload = api.archive(files)
        api.readback(payload, files)
        with ZipFile(BytesIO(payload)) as z:
            self.assertEqual(len(z.read("exclusions.jsonl").splitlines()), 2)
            self.assertEqual(api.read_json(z.read("manifest.json"))["training_count"], 0)
        for corrupt in (dict(files, other=b"x"), dict(files, **{"details.jsonl": b"missing"})):
            with self.assertRaises(ValueError):
                api.readback(api.archive(corrupt), files)
