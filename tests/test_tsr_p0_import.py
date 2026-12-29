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

    def sk_fixture(self):
        imp.countries.countries.return_value["SK"] = "Slovakia"
        imp.countries.rules.return_value["existing"].append("SK")
        self.root = self.base / "Europe" / "SK"
        image = self.root / "cam_front" / self.path.name
        image.parent.mkdir(parents=True)
        image.write_bytes(self.path.read_bytes())
        self.meta.update(path=str(image))
        self.job = "abcdef12" + "0" * 24
        self.options.update(root=self.root, country="SK", source_job=self.job, model="sk-tsr-v3")
        self.cfg = dict(directory=str(self.root), source_root=str(self.root), policy="sk-tsr-v3",
                        confidence=.8, labels=["OTHER", "speed"])
        self.hit.update(source="sk-tsr-v3", detection=.83)
        self.neighbor = dict(self.hit, box=[50, 50, 79, 79], detection=.82, score=.94)
        self.item = dict(self.meta, box=self.box, det=.83, shape="circle")
        self.pool.update(source_job=self.job, items=[self.item])
        self.rows = [dict(self.meta, hits=[self.hit, self.neighbor])]

    def run_sk(self):
        self.write(self.file, self.pool)
        self.write(self.folder / "status.json", dict(id=self.job, state="review", config=self.cfg))
        self.write(self.folder / "rows.json", self.rows)
        return imp.import_frames(self.file, **self.options)

    def test_sk_selection(self):
        self.sk_fixture()
        self.pool.update(count=2, items=[self.item, dict(self.item)])
        frames, info = self.run_sk()
        self.assertEqual((len(frames), info["scanned"], info["boxes"]), (1, 1, 2))
        self.assertEqual([(t["score"], t["usable"]) for t in frames[0]["targets"]],
                         [(.9, True), (.94, False)])
        frozen = imp.manifest.freeze_pool(frames, self.base / "frozen")
        self.assertFalse(json.loads(frozen.read_bytes())["frames"][0]["targets"][1]["usable"])
        self.pool.update(pool_id=self.pool["pool_id"] + "_clean", count=3)
        self.pool["items"].append(dict(self.item, box=self.neighbor["box"], det=.82))
        self.assertTrue(all(t["usable"] for t in self.run_sk()[0][0]["targets"]))

    def test_sk_no_fallback(self):
        self.sk_fixture()
        self.options["std_shape"] = lambda im, box: "unknown" if box == self.box else "circle"
        with self.assertRaisesRegex(ValueError, "no executable"):
            self.run_sk()

    def test_sk_reject(self):
        self.sk_fixture()
        other = self.job[:8] + "1" * 24
        for obj, key, value in [(self.item, "det", .84), (self.item, "box", [2, 3, 40, 40]),
                                (self.item, "score", .98), (self.item, "sha256", "0"*64),
                                (self.item, "boxes", []), (self.hit, "detection", None),
                                (self.hit, "label", "speed"), (self.hit, "source", imp.VERSION),
                                (self.cfg, "source_root", str(self.base)), (self.cfg, "country", "BR"),
                                (self.cfg, "detector", imp.VERSION), (self.cfg, "policy", "other"),
                                (self.options, "country", "BR"), (self.pool, "source_job", other),
                                (self.neighbor, "box", self.box)]:
            with self.subTest(key=key), patch.dict(obj, {key: value}), self.assertRaises(ValueError):
                self.run_sk()
        with patch.dict(self.pool, source_job=other), patch.dict(self.options, source_job=other):
            with self.assertRaises(ValueError):
                self.run_sk()
        self.pool.update(count=2, items=[self.item, dict(self.item, shape="triangle")])
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.run_sk()

    def test_sk_root_requires_country_evidence(self):
        self.sk_fixture()
        self.options["root"] = self.base
        self.cfg.update(directory=str(self.base), source_root=str(self.base))
        with self.assertRaisesRegex(ValueError, "SK task scope"):
            self.run_sk()

    def test_sk_excluded(self):
        self.sk_fixture()
        unused = self.root / "无用数据" / "cam_front" / self.path.name
        unused.parent.mkdir(parents=True)
        unused.write_bytes(b"unused")
        metadata = dict(path=str(unused), sha256=imp.sha(unused.read_bytes()))
        self.rows.append(dict(self.rows[0], **metadata))
        self.pool.update(count=2, items=[self.item, dict(self.item, **metadata)])
        frames, info = self.run_sk()
        self.assertEqual((len(frames), info["scanned"], info["valid"], info["excluded"]),
                         (1, 2, 1, 1))
