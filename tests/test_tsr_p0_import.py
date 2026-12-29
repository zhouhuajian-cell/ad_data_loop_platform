import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from tools import tsr_p0_import as imp


class ImportTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "RO"
        self.folder = self.base / "screen"
        self.folder.mkdir()
        self.path = self.root / "cam_front" / "1_1700000000000_1_2.png"
        self.path.parent.mkdir(parents=True)
        image = np.zeros((80, 80, 3), np.uint8)
        cv2.circle(image, (30, 30), 19, (255, 255, 255), -1)
        self.path.write_bytes(cv2.imencode(".png", image)[1].tobytes())
        self.digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.job = "abcdef1234"
        self.cfg = dict(country="RO", directory=str(self.root), detector="legacy-v2",
                        policy="legacy-v2", confidence=.8, labels=["OTHER"])
        self.box = [10, 10, 50, 50]
        self.meta = dict(path=str(self.path), width=80, height=80, sha256=self.digest)
        self.hit = dict(box=self.box, score=.9, source="legacy-v2", label="OTHER")
        self.item = dict(self.meta, boxes=[dict(box=self.box, score=.9, det=.5)])
        self.pool = dict(pool_id="SK_OTHER_SIM_abcdef12", source_job=self.job,
                         count=1, items=[self.item])
        self.file = self.base / "pool.json"
        self.options = dict(root=self.root, country="RO", source_job=self.job,
                            model="legacy-v2", cut=.8, screen_dir=self.folder,
                            std_shape=lambda im, box: "circle")
        for key, value in (("countries", {"RO": "Romania", "BR": "Brazil", "XY": "New"}),
                           ("rules", {"existing": ["RO"]})):
            mock = patch.object(imp.countries, key, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def write(self, name, data):
        name.write_text(json.dumps(data), encoding="utf8")

    def run_import(self):
        self.write(self.file, self.pool)
        self.write(self.folder / "status.json", dict(id=self.job, state="review", config=self.cfg))
        self.write(self.folder / "rows.json", [dict(self.meta, hits=[self.hit])])
        return imp.import_frames(self.file, **self.options)

    def test_legacy_and_clean(self):
        frames, info = self.run_import()
        self.assertEqual(frames[0]["targets"][0]["source"], "legacy-v2")
        self.assertEqual(frames[0]["timestamp_ms"], 1700000000000)
        self.assertEqual(info["candidates"], 1)
        frozen = imp.manifest.freeze_pool(frames, self.base / "out")
        self.assertEqual(imp.import_frames(frozen, **self.options)[0], frames)
        self.pool = dict(pool_id="CLEAN_TSR_1", country="RO", frames=[dict(path=str(self.path))])
        self.assertEqual(self.run_import()[0], frames)
        self.options["expected_snapshot"] = info["snapshot"]
        with self.assertRaisesRegex(ValueError, "snapshot"):
            self.run_import()

    def test_cli(self):
        self.run_import()
        args = ["import", str(self.file), str(self.base / "out"), "--root", str(self.root),
                "--country", "RO", "--model", "legacy-v2", "--cut", ".8", "--source-job",
                self.job, "--screen-dir", str(self.folder)]
        with patch.object(sys, "argv", args), patch("builtins.print") as output:
            imp.main()
        path = Path(json.loads(output.call_args.args[0])["pool"])
        self.assertEqual(json.loads(path.read_bytes())["frames"][0]["targets"][0]["shape"], "circle")

    def test_conflicts(self):
        for obj, key, value in [(self.hit, "source", imp.VERSION), (self.hit, "label", "car"),
                                (self.hit, "score", .89), (self.cfg, "labels", []),
                                (self.cfg, "policy", imp.VERSION), (self.cfg, "confidence", .2),
                                (self.item, "width", 100), (self.pool, "items", []),
                                (self.options, "screen_dir", None), (self.options, "source_job", ""),
                                (self.options, "std_shape", lambda im, box: "unknown")]:
            with self.subTest(key=key), patch.dict(obj, {key: value}), self.assertRaises(ValueError):
                self.run_import()
        self.cfg["confidence"] = self.options["cut"] = .95
        with self.assertRaisesRegex(ValueError, "below cut"):
            self.run_import()

    def test_change(self):
        def changed(im, box):
            self.path.write_bytes(b"changed")
            return "square"
        self.options["std_shape"] = changed
        with self.assertRaisesRegex(ValueError, "sha256"):
            self.run_import()

    def test_metadata_change(self):
        def changed(im, box):
            self.write(self.folder / "excluded.json", [self.digest])
            return "square"
        self.options["std_shape"] = changed
        with self.assertRaisesRegex(ValueError, "metadata changed"):
            self.run_import()

    def test_scope(self):
        for base in (self.base, self.root / "BR"):
            self.meta["path"] = self.item["path"] = str(base / "frame.png")
            Path(self.meta["path"]).parent.mkdir(exist_ok=True)
            Path(self.meta["path"]).write_bytes(self.path.read_bytes())
            with self.assertRaises(ValueError):
                self.run_import()

    def test_screen_review(self):
        imp.countries.rules.return_value = {"existing": []}
        with self.assertRaises(ValueError):
            self.run_import()
        self.write(self.folder / "approved.json", [self.digest])
        self.run_import()
        self.write(self.folder / "excluded.json", [self.digest])
        with self.assertRaises(ValueError):
            self.run_import()

    def test_prescreen(self):
        stem = "rc10m_" + self.job + "_000000"
        binding = dict(country="RO", model=imp.VERSION, cut=.8, min_px=24, review_required=False)
        rec = dict(binding, path=str(self.path), sha=self.digest, width=80, height=80,
                   stem=stem, task=self.job, n=1, usable=1,
                   dets=[dict(bbox=self.box, conf=.9, shape="circle", usable=True)])
        self.pool = dict(binding, ok=True, finished=True, done=1, total=1, usable=1,
                         source_dir=str(self.root), results=[rec])
        self.options.update(screen_dir=None, reviews=self.base, model=imp.VERSION)
        frames, _ = self.run_import()
        reviews = self.base / ("tsr_rc10m_" + self.job + ".json")
        self.write(reviews, {stem: dict(status="issue")})
        with self.assertRaises(ValueError):
            self.run_import()
        imp.countries.rules.return_value = {"existing": []}
        self.write(reviews, {stem: dict(status="approved", note="RO:stale")})
        with self.assertRaises(ValueError):
            self.run_import()
        self.write(reviews, {stem: dict(status="approved", note="RO:" + self.digest)})
        self.assertEqual(self.run_import()[0], frames)
        clean = self.base / "clean.json"
        self.write(clean, dict(pool_id="CLEAN_TSR_2", country="RO", frames=[self.meta]))
        self.assertEqual(imp.import_frames(clean, prescreen_file=self.file, **self.options)[0], frames)
        self.pool.pop("ok")
        self.pool.update(task=self.job, done=8187, total=8187)
        self.assertEqual(self.run_import()[0], frames)
        rec["model"] = "legacy-v2"
        with self.assertRaises(ValueError):
            self.run_import()
