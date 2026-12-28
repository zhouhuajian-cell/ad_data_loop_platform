import json
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dashboard.center_inventory import load_inventory, seed_demo
from dashboard.ro_inventory import build_snapshot, MODEL, SOURCE, TARGET, TASK


class InventoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.snap = base / "snapshots" / "1" / TASK
        self.snap.mkdir(parents=True)
        self.root = base / "out"
        sha = self.sha = "a" * 64
        self.thumb = base / "thumbs" / (sha + ".jpg")
        self.thumb.parent.mkdir()
        self.thumb.write_bytes(b"synthetic")
        path = SOURCE + "/0916-1/vin_device_2M/cam_st_x2f_front/M57_012/25467_1789548641049_13_0.jpg"
        hit = dict(box=[1, 2, 40, 50], score=.91, label=TARGET, source=MODEL,
                   tsr_class="traffic sign")
        self.row = dict(path=path, sha256=sha, width=1920, height=1080, ext="jpg",
                        hits=[hit], score=.91)
        meta = dict(country="RO", task=TASK[:10], model=MODEL, cut=.89)
        self.rec = dict(meta, path=path, sha=sha, stem="rc10m_890de4a3a0_000001",
                        width=1920, height=1080, usable=1,
                        dets=[dict(bbox=hit["box"][:], conf=.91, usable=True)])
        self.data = dict(config=dict(country="RO", target=TARGET, detector=MODEL,
                                     source_root=SOURCE, confidence=.89, parent_job="test"),
                         status=dict(id=TASK, state="running", matched=1, scanned=3, planned=8),
                         sim=dict(meta, results=[self.rec]), errors={}, excluded=[],
                         verified={sha: sha256(b"synthetic").hexdigest()}, rows=[self.row])

    def build(self):
        for name, obj in self.data.items():
            (self.snap / (name + ".json")).write_text(json.dumps(obj), encoding="utf8")
        return build_snapshot(self.snap, self.root)

    def evidence(self):
        return json.loads((self.root / "ro-evidence.json").read_bytes())

    def test_cli_idempotent(self):
        self.data["config"].update(target="", labels=[TARGET])
        summary = self.build()
        self.assertEqual(summary["sim_ready"], 1)
        row, = load_inventory(self.root)
        self.assertEqual((row["frame"], row["captured_at"], row["decision"]),
                         (25467, "2026-09-16T08:50:41.049Z", "pending"))
        self.assertTrue(self.evidence()["items"][row["id"]]["boxes"][0]["usable"])
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        result = subprocess.check_output([sys.executable, "-B", "-m", "dashboard.ro_inventory",
                                          "--snapshot", str(self.snap), "--root", str(self.root)])
        self.assertEqual(json.loads(result), summary)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_paths_and_duplicates(self):
        path = self.row["path"]
        self.data["rows"] = [dict(self.row, path=path.replace(a, b)) for a, b in
                             [("0916-1", "0916-废弃"), ("0916-1", "0916-1/trash"),
                              ("0916-1", "0916-１"), ("front", "rear"), ("M57_012", ".."),
                              ("M57_012", "M57_012/useless"), ("RO", "DE")]]
        self.data["rows"].extend([self.row, self.row])
        self.assertEqual(self.build()["reasons"], {"path": 7, "duplicate": 1})
        self.assertEqual(len(load_inventory(self.root)), 1)

    def test_filters(self):
        for field, bad in (("errors", {self.sha: "failed"}), ("excluded", [self.sha]),
                           ("verified", {}), ("verified", {self.sha: "b" * 64})):
            old = self.data[field]
            self.data[field] = bad
            self.assertEqual(self.build()["available"], 0)
            self.data[field] = old
        self.thumb.unlink()
        self.assertEqual(self.build()["available"], 0)
        self.assertEqual(self.evidence()["items"], {})

    def test_sim_conflicts_and_binding(self):
        self.build()
        original = load_inventory(self.root)[0]["target_id"]
        for result in ([], [self.rec] * 2, [dict(self.rec, usable=0)],
                       [dict(self.rec, path="other")], [dict(self.rec, model="other")]):
            self.data["sim"]["results"] = result
            self.assertEqual(self.build()["sim_ready"], 0)
            self.assertNotEqual(original, load_inventory(self.root)[0]["target_id"])
        self.data["sim"]["results"] = [self.rec]
        self.row["hits"][0]["box"][0] = 2
        self.assertEqual(self.build()["sim_ready"], 0)
        self.row["hits"][0]["box"][0] = -1
        self.assertEqual(self.build()["available"], 0)

    def test_rollback(self):
        self.build()
        before = self.evidence()
        self.data["rows"] = []
        replace = Path.replace

        def fail(path, target):
            if target.name == "inventory.json":
                raise OSError("failure")
            return replace(path, target)

        with patch.object(Path, "replace", fail), self.assertRaises(OSError):
            self.build()
        self.assertEqual(self.evidence(), before)
        self.assertEqual(len(load_inventory(self.root)), 1)

    def test_demo_and_other(self):
        seed_demo(self.root)
        before = load_inventory(self.root)
        with self.assertRaises(ValueError):
            self.build()
        (self.root / "demo.marker").unlink()
        with self.assertRaises(ValueError):
            self.build()
        self.assertEqual(load_inventory(self.root), before)

    def test_multiple_boxes(self):
        self.row["hits"].append(dict(self.row["hits"][0], box=[60, 60, 80, 80], score=.89))
        self.rec["dets"].insert(0, dict(bbox=[60, 60, 80, 80], conf=.89, usable=False))
        self.assertEqual(self.build()["sim_ready"], 1)
        boxes = self.evidence()["items"]["ro_" + self.sha]["boxes"]
        self.assertEqual([b["usable"] for b in boxes], [True, False])
        self.rec["dets"][0]["conf"] = .9
        self.assertEqual(self.build()["sim_ready"], 0)

    def test_wrong_source(self):
        self.data["config"]["source_root"] += "/other"
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse(self.root.exists())
