import copy

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import tsr_p1_audit as qa
from tsr_p0_manifest import freeze_pool, make_frame
from tsr_p0_package import build_package
from tsr_p0_queue import Queue


def write(path, obj):
    path.write_bytes(qa.encode(obj))
    return qa.sha(path.read_bytes())


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        parent = Path(tmp.name)
        self.root = root = parent / qa.ID
        root.mkdir()
        source = parent / "synthetic.jpg"
        source.write_bytes(cv2.imencode(".jpg", np.zeros((80, 80, 3), np.uint8))[1].tobytes())
        fid = self.fid = qa.sha(source.read_bytes())
        boxes = [[5, 5, 35, 35], [40, 40, 74, 74]]
        hits = [dict(box=b, shape="circle", usable=True, score=.99, source=qa.MODEL) for b in boxes]
        f = make_frame(dict(path=str(source), sha256=fid, camera="cam_a", timestamp_ms=1,
                            width=80, height=80, hits=hits), "RO", qa.TASK, qa.MODEL, qa.CUT, False)
        self.frame = f
        pool = freeze_pool([f], root / "pools", False)
        names = ["speed_limit_50.png", "ro_road_sign_g01.png", "warning_roadwork.png"]
        catalog = {s: [dict(material=name, sha256=qa.sha(name.encode()), shape=s,
                            semantic_verified=False, **{"class": "example"})]
                   for s, name in zip(qa.FAMILIES, names)}
        m = catalog["circle"][0]
        self.assets = {m["sha256"]: m}
        write(root / "materials.json", catalog)
        write(parent / "job.json", dict(material_digest=write(parent / "materials.json", catalog)))
        tracks = {t["target_id"]: dict(track_id=str(i), rank=1, quality=1.)
                  for i, t in enumerate(f["targets"])}
        self.sel = dict(p0_reason="bad", stage="candidate", reserved=False, targets={
            tid: dict(orig="circle", proposed=False, track=tr) for tid, tr in tracks.items()})
        write(root / "selection.json", {fid: self.sel})
        (parent / "scan").mkdir()
        files = {"tracks.json": tracks, "screen.json": {}, "history.json": {},
                 "suppress-samples.json": list(range(600)), "scan/complete.json": dict(parts={})}
        bindings = {n: write(parent / n, v) for n, v in files.items()}
        write(root / "job.json", dict(job_id=qa.ID, country="RO", source_job=qa.TASK, policy="p1.1",
              batch_size=100, candidates=1, pool_id=pool.stem, pool_sha256=qa.sha(pool.read_bytes()),
              scanned=24715, valid=20942, excluded=3773, boxes=19456, detected=8187,
              bindings=bindings, categories=dict(bad=1)))
        queue = Queue(str(root / "queue.db"))
        queue.enqueue(qa.ID, [f])
        token = queue.claim(qa.ID, "test")["token"]
        data = cv2.imencode(".jpg", np.ones((80, 80, 3), np.uint8)*100)[1].tobytes()
        output = root / "attempts" / fid / token / (qa.sha(data) + ".jpg")


        objects, entries, records = [], [], []
        for i, t in enumerate(f["targets"]):
            entry = dict(target_id=t["target_id"], material=m["material"], material_sha256=m["sha256"])
            entries.append(dict(entry, reason="rendered"))
            metrics = dict(aspect_ratio_relative=1., change_p95=23., outer_bright_fraction=.1,
                           bright_rim=0., strong_pixels=0, correlation=.8)
            objects.append(dict(entry, shape="circle", scene_shape="circle", renderer="test",
                source_bbox=t["box"], bbox=t["box"], semantic_verified=False,
                rc10m_check=dict(iou=.6, cut=.89, confidence=.91, matched=True),
                visual_check=dict(accepted=True, reasons=[], metrics=metrics), **{"class": "example"}))
            records.append(dict(object_index=i, status="passed", reason="OK",
                perception_release=dict(stage="tsr-output-qc"),
                pixel_check=dict(passed=True, reason="OK", fill=.8, contour_w=30, contour_h=30),
                model_check=dict(iou=.7, confidence=.6, class_id=4)))
        quality = dict(status="passed", passed=True, detector=qa.BASE_SHA, rc10m=True, cut=.89, min_iou=.5)
        payload = dict(image=str(output), image_sha256=qa.sha(data), objects=objects, quality=quality)
        a = dict(payload, targets=entries, rendered=True, number=1, mode="replay", squares={},
                 records=records, passed=True, reason="ok", route="passed")
        record = self.record = dict(frame=f, **payload)
        self.result = dict(frame_id=fid, token=token, batch_id=1, status="passed", reason="ok",
                           route="passed", attempts=[a], record=record)
        self.past = copy.deepcopy(dict(self.result, frame=f))
        queue.finish(qa.ID, token, self.result)
        queue.close()
        original = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: data if p == output else original(p)):
            self.package = build_package([dict(record, trace="new")], parent / "packages")
        source.unlink()


    def test_offline(self):
        sel = self.root / "chosen.json"
        write(sel, [self.fid])
        past = dict(self.past, reason="ok")
        write(self.root / "selection.json", {self.fid: dict(self.sel, p0_reason="ok")})
        job = qa.read(self.root / "job.json")
        write(self.root / "job.json", dict(job, categories=dict(ok=1)))
        with patch.object(qa, "JOB", self.root.parent), patch.object(
                qa, "baseline", return_value={self.fid: past}), patch.object(
                qa, "load_sources", return_value=[(self.frame, "candidate")]):
            report = qa.audit(self.root, self.package, sel)
            self.assertEqual(report["counts"]["rendered_objects"], 2)
            self.assertEqual(report["package"]["tracks"], 2)
            write(sel, [])
            with self.assertRaisesRegex(ValueError, "delivery_set"):
                qa.audit(self.root, self.package, sel)

    def delivery(self):
        return qa.delivery(self.package, {self.fid: self.record}, {self.fid: self.sel}, None)

    def test_duplicate_track(self):
        for t in self.sel["targets"].values():
            t["track"]["track_id"] = "duplicate"
        with self.assertRaisesRegex(ValueError, "duplicate_track"):
            self.delivery()

    def test_labels_without_jpeg(self):
        (self.package / (self.fid + ".jpg")).unlink()
        (self.package / (self.fid + ".xml")).write_bytes(b"<bad/>")
        with self.assertRaisesRegex(ValueError, "xml"):
            self.delivery()

    def test_changed_winner(self):
        self.record["objects"][0]["class"] = "different"
        with self.assertRaisesRegex(ValueError, "package_record"):
            self.delivery()

    def test_corrupt_jpeg(self):
        (self.package / (self.fid + ".jpg")).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "JPEG"):
            self.delivery()

    def test_evidence(self):
        for mutate in (lambda a: a["objects"][0]["rc10m_check"].update(confidence=.88),
                       lambda a: a["records"][0]["model_check"].update(iou=.49),
                       lambda a: a["objects"][0]["visual_check"]["metrics"].update(bright_rim=2),
                       lambda a: a["quality"].update(detector="fake"),
                       lambda a: a["records"].pop(), lambda a: a.update(number=2)):
            result = copy.deepcopy(self.result)
            mutate(result["attempts"][0])
            with self.assertRaises(ValueError):
                qa.terminal(self.frame, self.sel, self.assets, {}, self.past, result, qa.Counter())

    def test_other_target(self):
        self.record["objects"].pop()
        self.past["record"]["objects"].pop(0)
        totals = qa.recovery({self.fid: self.past}, {self.fid: self.record})
        self.assertEqual(totals["p0_passed_other_target"], 1)
        self.assertEqual(totals["p0_passed_same_objects"], 0)

    def test_retry_other_target(self):
        a = self.result["attempts"][0]
        e = a["targets"].pop(0)
        a["objects"].pop(0)
        a["records"].pop(0)
        a["records"][0]["object_index"] = 0
        a.update(number=2, mode="legacy")
        first = dict(number=1, mode="legacy", targets=[dict(e, reason="source_geometry")],
                     route="hold", passed=False, rendered=False, reason="source_geometry")
        self.result["attempts"].insert(0, first)
        counts = qa.Counter()
        qa.terminal(self.frame, self.sel, self.assets, {}, None, self.result, counts)
        self.assertEqual(counts["retry_other_target"], 1)
        self.assertEqual(counts["rendered_attempts"], 1)

    def test_square_full_frame(self):
        a = self.result["attempts"][0]
        t, o, r = self.frame["targets"][0], a["objects"][0], a["records"][0]
        t["shape"] = o["shape"] = o["scene_shape"] = "square"
        hit = r.pop("model_check")
        r.update(model_check=None, full_frame_check=hit)
        o["square_qc"] = dict(hit, location="original", decision="original_pass",
                              defects=[], semantic="unverified")
        a["squares"] = dict(total=1, wide=0, original_pass=1)
        plan = [(target, next(iter(self.assets.values()))) for target in self.frame["targets"]]
        self.assertEqual(qa.evidence(a, self.frame, plan, self.result["token"]), ("ok", "passed"))
        o["square_qc"]["confidence"] = .99
        with self.assertRaisesRegex(ValueError, "square_match"):
            qa.evidence(a, self.frame, plan, self.result["token"])


if __name__ == "__main__":
    unittest.main()
