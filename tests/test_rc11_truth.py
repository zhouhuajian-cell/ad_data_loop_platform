"""Synthetic controls for the offline RC11 evidence ledger. No RO image required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import cv2
import numpy as np

from tools import rc11_truth as t


def proposals(*boxes):
    return [dict(box=list(b), target_id=str(i)) for i, b in enumerate(boxes)]


def detections(*boxes):
    return [dict(box=list(b), score=.7, family="warning") for b in boxes]


class Alignment(unittest.TestCase):
    def test_identity_and_gates(self):
        targets = proposals([0, 0, 20, 20], [100, 30, 110, 40])
        raw = detections([0, 0, 10, 20], [102, 30, 110, 40], [40, 40, 50, 50],
                         [55, 55, 59, 59], [5, 0, 10, 20])
        raw[3]["score"] = .599999
        det, paired = t.align(targets, raw, "0")
        self.assertEqual([d["association"] for d in det],
                         ["replacement_parent", "unmodified", "extra", "weak", "partial_overlap"])
        self.assertEqual(paired, {"0": 0, "1": 1})
        self.assertNotIn("association", raw[0])
        for item in det:
            item["pixel_delta"] = {"pixels": 0}
        self.assertEqual(t.rank([], det, [0, 0, 11, 20]), "edit_contact")

    def test_do_not_assign_conflicts(self):
        targets = proposals([0, 0, 20, 20], [2, 0, 22, 20])
        obs = detections([0, 0, 20, 20], [1, 1, 20, 19])
        for a, b in ((targets, obs), (targets[::-1], obs[:1]), (targets[:1], obs[::-1])):
            det, paired = t.align(a, b, "0")
            self.assertEqual(paired, {})
            self.assertEqual({d["association"] for d in det}, {"ambiguous"})

    def test_integrity(self):
        with self.assertRaises(ValueError):
            t.index([{"frame_id": "x"}] * 2)
        raw = detections([1, 1, 20, 20])
        for value in (True, 1.01, .349, float("nan")):
            raw[0]["score"] = value
            with self.assertRaises(ValueError):
                t.align(proposals([1, 1, 20, 20]), raw, "0")
        with self.assertRaises(ValueError):
            t.align(proposals([1, 1, 20, 20]), [], "1")

    def test_rank_is_exhaustive(self):
        box = [0, 0, 10, 10]
        known = [dict(overlap_px=0, pixel_delta=dict(pixels=0))]
        uncertain = [dict(box=[20, 20, 30, 30], association="extra", pixel_delta=dict(pixels=0))]
        self.assertEqual(t.rank([], [], box), "no_other_proposal")
        self.assertEqual(t.rank(known, [], box), "other_candidates")
        self.assertEqual(t.rank(known, uncertain, box), "supplement")
        known[0]["pixel_delta"]["pixels"] = 1
        self.assertEqual(t.rank(known, uncertain, box), "edit_contact")


class Counterfactual(unittest.TestCase):
    def test_reject_unchanged_and_divergent(self):
        base = np.full((64, 64, 3), 127, np.uint8)
        with self.assertRaises(ValueError):
            t.pixels(base, base, [1, 1, 25, 25], [])
        target = base.copy()
        target[5:15, 5:15] = 240
        neighbor = {"box": [32, 32, 48, 48],
                    "target_id": "n",
                    "pixel_delta": dict(pixels=0, core_pixels=0, core_size=144, max_delta=0, target_id="n")}
        result = t.pixels(base, target, [1, 1, 25, 25], [neighbor])
        self.assertEqual(result["inside"], 100)
        self.assertEqual(result["outside"], 0)
        self.assertEqual(result["bounds"], [5, 5, 15, 15])
        target[32:40, 32:40] = 200
        with self.assertRaises(ValueError):
            t.pixels(base, target, [1, 1, 25, 25], [neighbor])

    def test_image_identity(self):
        ok, arr = cv2.imencode(".jpg", np.zeros((32, 48, 3), np.uint8))
        self.assertTrue(ok)
        self.assertEqual(t.decode(arr.tobytes(), dict(width=48, height=32)).shape, (32, 48, 3))
        for raw, w in ((arr.tobytes()[:-3], 48), (arr.tobytes(), 47)):
            with self.assertRaises(ValueError):
                t.decode(raw, dict(width=w, height=32))

    def test_independent_drift_raises_priority(self):
        base = np.full((64, 64, 3), 127, np.uint8)
        target = base.copy()
        target[5:15, 5:15] = 240
        target[36:40, 36:40] = 240
        det = [dict(box=[32, 32, 48, 48], association="unmodified")]
        t.pixels(base, target, [1, 1, 25, 25], [], det)
        self.assertEqual(det[0]["pixel_delta"]["pixels"], 16)
        self.assertEqual(t.rank([], det, [1, 1, 25, 25]), "edit_contact")

    def test_offline_viewer_quotes_script_input(self):
        row = dict(frame_id="f"*64, page=1, review_queue="supplement", width=64, height=64,
                   synthetic={"bbox": [1, 1, 3, 3], "class": "x"}, source_parent={"box": [1, 1, 3, 3]},
                   scene={"review_note": "</script><b>unsafe", "p1_note": "x"}, pixel_evidence={"bounds": [0, 0, 3, 3],
                                                                           "inside_ratio": .9},
                   alternate=None, neighbors=[], original_independent=[])
        with TemporaryDirectory() as tmp:
            raw = t.viewer([row], Path(tmp) / "example", Path(tmp) / "output")
        self.assertEqual(raw.count(b"</script>"), 1)
        self.assertNotIn(b"<b>unsafe", raw)
        self.assertIn(b"../example/", raw)

    def test_never_overwrite_or_mix_inputs(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            with self.assertRaises(FileExistsError):
                t.publish([], {}, path, path)
            with self.assertRaises(ValueError):
                t.audit(path, path, path / "subdir")
            self.assertEqual(list(path.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
