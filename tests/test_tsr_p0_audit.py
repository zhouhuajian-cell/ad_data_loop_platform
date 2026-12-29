import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

import cv2
import numpy as np

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import tsr_p0_audit as audit
from tsr_p0_engine import BASE_SHA, process
from tsr_p0_manifest import freeze_pool, make_frame
from tsr_p0_package import build_package
from tsr_p0_queue import Queue
from tsr_p0_report import summarize


def picture(path, level):
    raw = cv2.imencode(path.suffix, np.full((64, 64, 3), level, np.uint8))[1].tobytes()
    path.write_bytes(raw)
    return audit.sha(raw)


class Synthetic:
    def __init__(self, index):
        self.index = index
        self.n = 0

    def attempt(self, image, frame, plan, folder):
        self.n += 1
        t, m = plan[0]
        entry = dict(target_id=t["target_id"], material=m["material"], material_sha256=m["sha256"])
        if self.index == 2:
            return dict(targets=[dict(entry, reason="blocked")], rendered=False, passed=False,
                        reason="blocked", route="hold")
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "tmp.jpg"
        sha = picture(path, 100 + self.index * 10 + self.n)
        dest = folder / (sha + ".jpg")
        path.rename(dest)
        ok = self.index == 0 or self.n > 1
        obj = dict(entry, bbox=t["box"], source_bbox=t["box"], shape="circle", scene_shape="circle",
                   semantic_verified=False, rc10m_check=dict(matched=ok, cut=.5, iou=.8,
                   confidence=.8 if ok else .4), **{"class": "speed_limit_50"})
        rec = dict(object_index=0, status="passed", reason="OK", pixel_check=dict(passed=True),
                   model_check=dict(class_id=0, confidence=.8, iou=.7))
        return dict(targets=[dict(entry, reason="rendered")], rendered=True, passed=ok,
                    reason="ok" if ok else "rc10m_unmatched", route="passed" if ok else "exception",
                    image=str(dest), image_sha256=sha, objects=[obj], records=[rec], squares={},
                    quality=dict(status="passed", passed=True, rc10m=ok, detector=BASE_SHA,
                                 min_iou=.5, cut=.5))


class TestAudit(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.gettempdir()).resolve()
        if os.name == "nt" and not str(base).startswith("\\\\?\\"):
            base = Path("\\\\?\\" + str(base))
        temp = tempfile.TemporaryDirectory(dir=str(base))
        self.addCleanup(temp.cleanup)
        root = self.root = Path(temp.name) / "private_job"
        (root / "RO").mkdir(parents=True)
        assets = []
        frames = []
        for i in range(3):
            path = root / ("%s.jpg" % i)
            frames.append(make_frame(dict(path=str(path), sha256=picture(path, i),
                          width=64, height=64, camera="front", timestamp_ms=i,
                          hits=[dict(box=[5, 5, 40, 40], shape="circle", usable=True, score=.9)]),
                          "RO", "source", "model", .5))
        for i in range(2):
            path = root / "RO" / ("%s.png" % i)
            assets.append(dict(material=path.name, path=str(path), sha256=picture(path, i),
                          shape="circle", semantic_verified=False, **{"class": "speed_limit_50"}))
        materials = dict(circle=assets)
        (root / "materials.json").write_bytes(audit.encode(materials))
        pool = freeze_pool(frames, root / "pools")
        job = dict(country="RO", source_job="source", batch_size=2, job_id=root.name,
                   pool_id=pool.stem, pool_sha256=audit.sha(pool.read_bytes()), candidates=3,
                   scanned=3, valid=3, detected=3, excluded=0, boxes=3,
                   material_digest=audit.sha(audit.encode(materials)))
        (root / "job.json").write_bytes(audit.encode(job))
        q = Queue(root / "queue.db")
        self.addCleanup(q.close)
        q.enqueue(root.name, frames, 2)
        self.results = []
        for i, frame in enumerate(frames):
            claim = q.claim(root.name, "owner")
            token = claim["token"]
            result = process(Synthetic(i), frame, materials, root / "attempts" / frame["frame_id"] / token)
            result.update(token=token, batch_id=claim["batch_id"])
            q.finish(root.name, token, result)
            self.results.append(result)
        self.db = q.db
        self.summary = summarize(dict(job, state="processed"), self.results, q.stats(root.name))
        (root / "summary.json").write_bytes(audit.encode(self.summary))
        self.records = [r["record"] for r in self.results[:2]]
        self.package = build_package(self.records, root / "output")

    def cli(self, success):
        p = subprocess.run([sys.executable, str(TOOLS / "tsr_p0_audit.py"), str(self.root),
                            "--package", str(self.package)], capture_output=True, text=True)
        self.assertNotIn("private_job", p.stdout + p.stderr)
        self.assertEqual(p.returncode, 0 if success else 1, p.stdout + p.stderr)
        return json.loads(p.stdout)

    def test_success_and_running(self):
        counts = self.cli(True)["counts"]
        self.assertEqual([counts[k] for k in ("first_passed", "recovered", "qc_passed", "failed")],
                         [1, 1, 2, 1])
        self.db.execute("UPDATE items SET state='running' WHERE seq=1")
        self.assertFalse(self.cli(False)["ok"])
        self.summary["state"] = "running"
        (self.root / "summary.json").write_bytes(audit.encode(self.summary))
        with self.assertRaisesRegex(ValueError, "unfinished"):
            audit.audit(self.root)

    def test_tamper(self):
        for change in (
            lambda r: r.update(batch_id=2),
            lambda r: r["attempts"].pop(0),
            lambda r: r["attempts"][0].update(passed=True),
            lambda r: r["attempts"][0]["targets"][0].update(material="wrong"),
            lambda r: r["attempts"][1]["records"][0]["pixel_check"].update(passed=False),
            lambda r: r["attempts"][1]["objects"][0]["rc10m_check"].update(confidence=.1),
            lambda r: r["attempts"][1]["records"][0].update(object_index=1),
            lambda r: r["record"]["objects"][0].update(shape="square"),
        ):
            result = json.loads(audit.encode(self.results[1]))
            change(result)
            self.db.execute("UPDATE items SET result=? WHERE seq=1", (json.dumps(result),))
            with self.assertRaises(ValueError):
                audit.audit(self.root)

    def test_package(self):
        partial = build_package(self.records[:1], self.root / "partial")
        with self.assertRaisesRegex(ValueError, "package_coverage"):
            audit.audit(self.root, partial)
        self.records[0]["batch_id"] = 2
        wrong = build_package(self.records, self.root / "wrong")
        with self.assertRaises(ValueError):
            audit.audit(self.root, wrong)
        next(self.package.glob("*.xml")).write_bytes(b"bad")
        self.cli(False)

    def test_extra_failed_frame(self):
        failed = audit.load(self.db.execute("SELECT frame FROM items WHERE seq=2").fetchone()[0])
        fake = audit.load(audit.encode(self.records[0]))
        fake["frame"] = failed
        fake["objects"][0]["target_id"] = failed["targets"][0]["target_id"]
        path = self.root / "fake.jpg"
        fake.update(image=str(path), image_sha256=picture(path, 200))
        package = build_package(self.records + [fake], self.root / "extra")
        with self.assertRaisesRegex(ValueError, "package_coverage"):
            audit.audit(self.root, package)

    def test_multi(self):
        frame = self.records[0]["frame"]
        t = frame["targets"][0]
        other = dict(t, target_id="b" * 64, score=.95)
        material = audit.load((self.root / "materials.json").read_bytes())
        rounds = audit.plans(dict(targets=[t, other]), material)
        self.assertEqual([len(p) for p in rounds], [2, 2, 1, 1])
        self.assertEqual(rounds[2][0][0], other)
        a = self.results[0]["attempts"][0]
        a["targets"].append(dict(a["targets"][0], target_id=other["target_id"],
                                 material=rounds[0][1][1]["material"],
                                 material_sha256=rounds[0][1][1]["sha256"]))
        with self.assertRaisesRegex(ValueError, "object_count"):
            audit.outcome(a, rounds[0], frame, Path(a["image"]).parent, audit.Counter())

    def test_files(self):
        for path in (self.root / "0.jpg", self.root / "RO" / "0.png",
                     Path(self.records[0]["image"]), next((self.root / "pools").glob("*.json"))):
            raw = path.read_bytes()
            path.write_bytes(raw + b"x")
            with self.assertRaises(ValueError):
                audit.audit(self.root)
            path.write_bytes(raw)

    def test_qc3(self):
        q = dict(model="QC3", cut=.75, matched=True, unavailable=False, confidence=.9,
                 iou=.8, class_id=1, mode="full", review_only=True, route="candidate")
        obj = dict(shape="square", qc3_check=q, square_qc=dict(location="wide", defects=[],
                   decision="review_located", semantic="unverified"),
                   rc10m_check=dict(cut=.5, matched=True, confidence=.7, iou=.8))
        r = dict(reason="no_matching_detection")
        audit.secondary(obj, r, .5, audit.Counter())
        q["route"] = "hold"
        with self.assertRaises(ValueError):
            audit.secondary(obj, r, .5, audit.Counter())


if __name__ == "__main__":
    unittest.main()
