import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from tools import eval_square_qc3 as q


class TestHoldout(unittest.TestCase):
    def test_threshold_and_priority(self):
        box = [0, 0, 30, 30]
        self.assertEqual(q.match(box, [([0, 0, 15, 30], 0.35, 0)]), 0)
        self.assertIsNone(q.match(box, [(box, 0.349, 1), ([0, 0, 14, 30], 1.0, 0)]))
        self.assertEqual(q.match(box, [(box, 0.4, 4), ([0, 0, 20, 30], 1.0, 1)]), 4)
        self.assertEqual(q.choices(0, 4, 3)["crop_then_full"], 0)
        self.assertEqual(q.choices(None, None, 3)[q.MODES[-1]], 3)
        self.assertFalse(q.eligible([0, 0, 23, 50]))

    def test_training(self):
        for lines in [[], ["oops"]]:
            with self.assertRaises(ValueError):
                q.sources(lines)
        with tempfile.TemporaryDirectory() as tmp, patch.object(q, "RC", Path(tmp)):
            p = Path(tmp) / "panels1"
            p.mkdir()
            for split, n in [("native", 120), ("external", 38)]:
                rows = [
                    dict(country="RO", sha=f"{i:064x}", source_sha="a" * 64)
                    for i in range(n)
                ]
                (p / (split + ".jsonl")).write_text("\n".join(map(json.dumps, rows)))
            audit = q.defaultdict(q.Counter)
            self.assertEqual(list(q.panels({"a" * 64}, set(), audit)), [])
            self.assertEqual(audit["native/RO"]["fit_overlap"], 120)

    def test_metrics(self):
        box = [1, 1, 28, 28]
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            q, "decode", return_value=None
        ), patch.object(
            q,
            "predict",
            side_effect=[[(box, 0.8, 4)], [], [(box, 0.9, 0)], [(box, 0.8, 4)]],
        ):
            path = Path(tmp) / "image"
            path.write_bytes(b"x")
            stats = q.evaluate(
                None,
                [
                    ("val", path, q.digest(b"x"), [("semantic", box, 4)], False),
                    ("external/RO", path, q.digest(b"x"), [], True),
                ],
            )
            c = stats["val/guide"]
            self.assertEqual(c["crop_then_full_accuracy"], 1)
            self.assertIsNone(c["crop_conditional"])
            self.assertEqual(c["wide_accuracy"], 0)
            self.assertEqual(stats["external/RO"]["empty_with_predictions"], 1)
            with self.assertRaises(ValueError):
                q.evaluate(None, [("val", path, "a" * 64, [], False)])

    def test_exclusions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = {"a" * 64: dict(split="train"), "b" * 64: dict(split="val")}
            (root / "sources.json").write_text(json.dumps(records))
            file = root / "train-sha.txt"
            file.write_text("a" * 64)
            self.assertEqual(q.exclusions(root), ({"a" * 64}, set(records)))
            file.write_text("c" * 64)
            with self.assertRaises(ValueError):
                q.exclusions(root)

    def test_crop(self):
        import numpy as np

        class Fake:
            def predict(self, image, **kwargs):
                self.size = kwargs["imgsz"]
                h, w = image.shape[:2]
                boxes = SimpleNamespace()
                boxes.data = SimpleNamespace(
                    cpu=lambda: np.array([[0, 0, w, h, 0.9, 0]])
                )
                return [SimpleNamespace(boxes=boxes)]

        model = Fake()
        image = np.zeros((60, 80, 3), np.uint8)
        hit = q.predict(model, image, [10, 5, 50, 35], 0.35)[0]
        self.assertEqual(model.size, 960)
        np.testing.assert_allclose(hit[0], [0, 0, 64, 49])
        self.assertEqual(q.predict(model, image)[0][0], [0, 0, 80, 60])
        self.assertEqual(model.size, 1280)
