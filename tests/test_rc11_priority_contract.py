"""Offline RC10M compatibility tests. RC11_CONTRACT_ROOT may point to a candidate checkout."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
TOOLS = Path(os.environ.get("RC11_CONTRACT_ROOT", HERE)) / "tools"
MODEL = "rc10m-front-v1-4178ea42ca6b-acb72cb22996"
WEIGHT = "4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7"
POLICY = "acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e"
TASK = "123456789a"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(name):
    spec = importlib.util.spec_from_file_location(name, TOOLS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class PriorityContract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.images = self.base / "images"
        self.images.mkdir()
        self.state = self.base / "state"
        self.cache = self.state / MODEL
        self.cache.mkdir(parents=True)
        self.config = self.base / "tsr_precision_profile.json"
        self.receipt = self.base / "tsr_priority_receipt.json"
        self.raw = b"synthetic-0"
        self.image = SimpleNamespace(shape=(96, 128, 3))
        modules = patch.dict(sys.modules, {
            "rc10m_infer": SimpleNamespace(VERSION=MODEL, WEIGHT=WEIGHT, POLICY=POLICY),
            "rc10m_countries": SimpleNamespace(
                choose=lambda code, root, cfg: "RO",
                rules=lambda: dict(existing=["RO"], thresholds={}),
                threshold=lambda country, cfg: .89,
                capability=lambda country: {"available": False}),
            "batch_replace": SimpleNamespace(
                std_shape=lambda im, box: "square" if box[0] == 0 else "unknown"),
            "cv2": SimpleNamespace(IMREAD_COLOR=1, IMREAD_IGNORE_ORIENTATION=2,
                                    imdecode=lambda data, flags: self.image, error=RuntimeError),
            "numpy": SimpleNamespace(frombuffer=lambda data, dtype: data, uint8=bytes),
            "PIL": SimpleNamespace(Image=SimpleNamespace(open=lambda stream: self.fake_photo())),
            "quality_contract": SimpleNamespace(iou=lambda a, b: float(a == b)),
        })
        modules.start()
        self.addCleanup(modules.stop)
        self.priority = load("rc11_priority")
        self.index = load("tsr_precision_index")
        self.loop = load("rc10m_loop")
        self.loop.BASE = self.state
        # Map only the synthetic input directory to the worker's permitted data root.
        self.loop.Path = lambda value: self.images.resolve() if str(value) == "/data" else Path(value)
        self.loop.subprocess = SimpleNamespace(Popen=self.unexpected_inference)
        self.profile = dict(rule="large24", revision="a" * 16, version=MODEL)

    @staticmethod
    def fake_photo():
        from contextlib import nullcontext
        return nullcontext(SimpleNamespace(getexif=lambda: {}))

    @staticmethod
    def unexpected_inference(*args, **kwargs):
        raise AssertionError("cache hit unexpectedly attempted inference")

    def populate(self):
        # Mixed, reserve-only, unrecognized shape, no accepted detections, repeated image.
        examples = [
            [([0, 0, 24, 24], .89), ([50, 50, 65, 62], .99),
             ([0, 0, 27, 27], .88), ([100, 1, 129, 30], .99)],
            [([3, 3, 19, 19], .95)],
            [([2, 2, 26, 26], .999)],
            [([4, 4, 24, 24], .88)],
        ]
        for i, case in enumerate(examples):
            data = ("synthetic-" + str(i)).encode()
            (self.images / ("%d.jpg" % i)).write_bytes(data)
            scores = [dict(bbox=b, conf=s) for b, s in case]
            (self.cache / (sha(data) + ".json")).write_bytes(json.dumps(scores).encode())
        (self.images / "4.jpg").write_bytes(b"synthetic-1")

    def screen(self, profile, cut=None):
        output = self.base / ("prescreen_" + TASK + ".json")
        progress = self.base / "progress.json"
        args = SimpleNamespace(dir=str(self.images), out=str(output), progress=str(progress),
                               pin_class="RC10M:RO" + (":DEFAULT" if cut is None else ""),
                               conf=.5 if cut is None else cut, min_px=24, limit=100)
        with patch.object(self.index, "load_profile", return_value=profile):
            self.assertEqual(self.loop.screen(args), 0)
        return json.loads(output.read_text()), json.loads(progress.read_text())

    def test_original_results_cache_jobs_restore_and_jpeg_verification_are_unchanged(self):
        self.populate()
        def saved_files():
            return {p.relative_to(self.state): p.read_bytes() for p in self.state.rglob("*.json")}

        original, old_progress = self.screen(None)
        before = saved_files()
        self.assertEqual((original["cached"], original["hits"], original["usable"]), (5, 4, 1))
        self.assertNotIn("priority", old_progress)
        updated, progress = self.screen(self.profile)
        self.assertEqual(saved_files(), before)
        view = updated.pop("priority_index")
        meta = progress.pop("priority")
        self.assertEqual(updated.pop("priority"), meta)
        self.assertEqual(updated, original)
        self.assertEqual(progress, old_progress)
        self.assertEqual(view["meta"], meta)
        self.assertIs(view["training_eligible"], False)
        self.assertEqual((meta["primary"], meta["reserve_only"], meta["simulatable"]), (2, 2, 1))
        self.assertEqual((meta["primary_boxes"], meta["reserve_boxes"]), (2, 3))
        self.assertEqual([r["file"] for r in view["rows"]], ["0.jpg", "1.jpg", "2.jpg", "4.jpg"])
        self.assertEqual(view["rows"][1]["sha"], view["rows"][-1]["sha"])
        self.assertEqual([b["group"] for b in view["rows"][0]["boxes"]], ["priority", "reserve"])
        rec = original["results"][0]
        self.assertEqual(self.loop.restore(rec["stem"], rec["path"], "RO", self.raw, self.image), rec)
        with self.assertRaises(ValueError):
            self.loop.restore(rec["stem"], rec["path"], "RO", b"changed", self.image)
        objects = [dict(bbox=[0, 0, 24, 24]), dict(bbox=[0, 0, 24, 24])]
        digest = self.loop.verify_render(self.loop.Inference(), rec["path"], objects, rec["cut"])
        self.assertEqual(digest, sha(self.raw))
        self.assertEqual([o["rc10m_check"]["matched"] for o in objects], [True, False])
        self.assertEqual(saved_files(), before)
        self.assertEqual(self.screen(None), (original, old_progress))  # rollback

    def test_unrelated_history_is_never_rewritten_or_reclassified(self):
        self.populate()
        task = "abcdef0123"
        stem = "rc10m_" + task + "_000045"
        prior = dict(stem=stem, task=task, path=str(self.images / "0.jpg"), country="RO",
                     model=MODEL, width=128, height=96, cut=.90, min_px=24, sha=sha(self.raw),
                     dets=[dict(bbox=[0, 0, 24, 24], conf=.94, usable=True, shape="square")])
        job = self.state / "jobs" / (stem + ".json")
        job.parent.mkdir()
        raw = json.dumps(prior, indent=1).encode()
        job.write_bytes(raw)
        stamp = job.stat().st_mtime_ns
        self.screen(self.profile)
        self.assertEqual(self.loop.restore(stem, prior["path"], "RO", self.raw, self.image), prior)
        with self.assertRaises(ValueError):
            self.loop.restore(stem, prior["path"], "DE", self.raw, self.image)
        self.assertEqual((job.read_bytes(), job.stat().st_mtime_ns), (raw, stamp))

    def test_manual_cut_and_no_simulation_still_publish_all_hits(self):
        self.populate()
        output, progress = self.screen(self.profile, .99)
        self.assertEqual((progress["hits"], progress["usable"], output["results"]), (2, 0, []))
        self.assertEqual([r["primary"] for r in output["priority_index"]["rows"]], [0, 1])
        self.assertEqual(output["priority"]["cut"], .99)
        self.assertNotIn("priority_index", progress)

    def test_priority_failures_never_remove_ordinary_results(self):
        self.populate()
        original, old_progress = self.screen(None)
        with patch.dict(sys.modules, {"tsr_precision_index": None}):
            output, progress = self.screen(self.profile)
            self.assertTrue(output.pop("priority_error"))
            self.assertTrue(progress.pop("priority_error"))
            self.assertEqual((output, progress), (original, old_progress))
        for method in ("add", "finish"):
            with self.subTest(method=method), patch.object(
                    self.index.PriorityIndex, method, side_effect=ValueError("bad metadata")):
                output, progress = self.screen(self.profile)
                self.assertTrue(output.pop("priority_error"))
                self.assertTrue(progress.pop("priority_error"))
                self.assertEqual((output, progress), (original, old_progress))

    def test_profile_needs_matching_approval_and_exact_bytes(self):
        self.assertIsNone(self.index.load_profile(MODEL, WEIGHT, POLICY, self.config))
        identity = dict(version=MODEL, weight=WEIGHT, policy=POLICY, rule="large24",
                        gate_sha=sha((TOOLS / "rc11_priority.py").read_bytes()))
        approval = dict(identity, schema="tsr-approval-1", accepted=True)
        def write_profile(receipt):
            self.receipt.write_bytes(json.dumps(receipt).encode())
            args = dict(identity, schema="tsr-priority-1", validation="accepted",
                        receipt=sha(self.receipt.read_bytes()))
            self.config.write_bytes(json.dumps(args).encode())

        def read_profile():
            return self.index.load_profile(MODEL, WEIGHT, POLICY, self.config)

        write_profile(approval)
        self.assertEqual(read_profile()["rule"], "large24")
        self.receipt.write_bytes(self.receipt.read_bytes() + b"\n")
        with self.assertRaises(ValueError):
            read_profile()
        for change in (dict(accepted=1), dict(rule="strict95"), dict(version="another"),
                       dict(weight="b" * 64), dict(policy="c" * 64), dict(gate_sha="d" * 64)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                write_profile(dict(approval, **change))
                read_profile()

    def test_short_edge_and_global_score_boundaries(self):
        cases = [(15, .989, "reserve"), (15, .99, "priority"),
                 (16, .949, "reserve"), (23, .95, "priority"),
                 (24, .89, "priority"), (24, .889, "excluded")]
        for edge, conf, expected in cases:
            with self.subTest(edge=edge, score=conf):
                self.assertEqual(self.priority.route([1, 2, 50, edge + 2], conf, .89,
                                                     "tiny99_small95"), expected)
        for bad in (True, float("nan"), float("inf"), -0.01, 1.001):
            with self.assertRaises(ValueError):
                self.priority.route([0, 0, 30, 30], bad, .89, "large24")

    def test_no_unknown_or_duplicate_frame_can_enter_index(self):
        idx = self.index.PriorityIndex(self.profile, TASK, "RO", .89)
        row = ("rc10m_" + TASK + "_000001", "frame.jpg", sha(self.raw), 30, 40)
        hit = dict(bbox=[0, 0, 24, 24], conf=.89, usable=True, shape="square")
        for invalid in (dict(conf=.88), dict(usable=1), dict(bbox=[0, 0, 31, 30])):
            with self.assertRaises(ValueError):
                idx.add(*row, [dict(hit, **invalid)])
        idx.add(*row, [hit])
        with self.assertRaises(ValueError):
            idx.add(*row, [hit])
        with self.assertRaises(ValueError):
            idx.finish(dict(hits=1, usable=1, model=MODEL, country="BR", cut=.89))


if __name__ == "__main__":
    unittest.main()
