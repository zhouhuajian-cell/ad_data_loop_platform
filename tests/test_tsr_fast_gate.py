"""Run with the detector environment (OpenCV and render helpers)."""
from collections import Counter
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import numpy as np
import run_tsr_detect_pool as worker
import tsr_fast_gate as gate


class FastGateTest(unittest.TestCase):
    def pick(self, preset="balanced", night=True, assets=None, **changes):
        frame = dict(width=1920, height=1080, time_tag="夜晚" if night else "白天")
        box = dict(label="mandatory", confidence=.55, box=[100, 100, 141, 141],
                   sharpness=80, contrast=20, color_ok=True, observed="circle",
                   direction=None, night_detail=False)
        box.update(changes)
        policy = worker.QUALITY_PRESETS[preset]
        if assets is None:
            assets = Counter({("circle", None): 1})
        return list(gate.select(frame, [box], assets, policy, policy["min_side"], Counter()))

    def test_same_evidence_rechecked(self):
        self.assertTrue(self.pick())
        self.assertFalse(self.pick("strict", confidence=.49))
        self.assertFalse(self.pick(assets=Counter({("square", None): 1})))
        self.assertFalse(self.pick(color_ok=False))

    def test_geometry(self):
        for box in ([1, 30, 50, 80], [10, 10, 100, 39], [0, 0, 1920, 1080],
                    [10, 10, 37, 37], [20, 20, 630, 630]):
            self.assertFalse(self.pick(box=box), box)

    def test_night_threshold(self):
        self.assertTrue(self.pick(confidence=.35))
        self.assertFalse(self.pick(confidence=.349))
        self.assertFalse(self.pick(night=False, confidence=.35))
        self.assertFalse(self.pick(label="speed_limit", confidence=.36))
        self.assertFalse(self.pick(sharpness=19))

    def test_night_rescue_requires_detail(self):
        kwargs = dict(observed="unknown", box=[100, 100, 162, 140])
        self.assertFalse(self.pick(**kwargs))
        self.assertTrue(self.pick(night_detail=True, **kwargs)[0]["night_recovered"])
        self.assertFalse(self.pick(night_detail=True, night=False, **kwargs))
        self.assertFalse(self.pick(night_detail=True, confidence=.49, **kwargs))
        self.assertFalse(gate.night_detail(np.zeros((40, 40), np.uint8)))

    def test_triangle_orientation(self):
        kwargs = dict(label="warning", observed="triangle", assets=Counter({("triangle", "up"): 3}))
        self.assertFalse(self.pick(**kwargs))
        self.assertFalse(self.pick(direction="down", **kwargs))
        self.assertTrue(self.pick(direction="up", **kwargs))

    def test_invalid_country_and_source_change(self):
        with tempfile.TemporaryDirectory() as root:
            for code in ("EU", "../TH", ""):
                with self.assertRaises(ValueError):
                    gate.inventory(code, root)
            p = Path(root) / "sample"
            p.write_bytes(b"A")
            key = worker._stamp(p)
            p.write_bytes(b"ABC")
            self.assertNotEqual(worker._stamp(p), key)


if __name__ == "__main__":
    unittest.main()
