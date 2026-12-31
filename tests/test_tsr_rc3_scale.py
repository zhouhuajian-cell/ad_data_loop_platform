from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
from collections import Counter

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import tsr_rc3_scale as scale


def hit(box, decision="front", score=.9, **kwargs):
    return dict(box=box, decision=decision, score=score,
                detector_box=kwargs.pop("raw", box), **kwargs)


def frame(boxes, hits):
    counts = {b: Counter() for b in scale.BINS}
    scale._frame(counts, [{"box": b} for b in boxes], hits, (960, 720))
    return scale._country(counts)


class TestScale(unittest.TestCase):
    def test_size_boundaries_and_empty(self):
        for size in ((1920, 1080), (1080, 1920)):
            for s, group in zip((15, 16, 32, 64), scale.BINS):
                self.assertEqual(scale._bin([3, 1, 3+s, 150], size), group)
        result = frame([], [])
        self.assertIsNone(result["total"]["auto_front"]["r"])
        self.assertIsNone(result["<8"]["fixed_max"]["gap_pp_90"])

    def test_oracle_can_beat_greedy(self):
        truth = [[0,0,10,10], [4,0,14,10]]
        # A single broad detection prefers the first GT; the second has no alternative.
        result = frame(truth, [hit([1,0,11,10]), hit([0,0,10,10], score=.7)])
        self.assertEqual(result["total"]["added"]["tp"], 1)
        self.assertEqual(result["8-16"]["fixed_max"]["tp"], 2)
        self.assertEqual(result["total"]["fixed_max"]["missing_to_90"], 0)
        self.assertEqual(result["total"]["auto_front"]["gap_pp_90"], 40)
        self.assertEqual(scale._maximum([[0, 1], [1, 2], [0]]), {0, 1, 2})

    def test_one_assignment_across_bins(self):
        result = frame([[0,0,7,9], [0,0,9,9]], [hit([0,0,8,9])])
        for field in ("primary", "added", "candidates", "auto_front", "fixed_max"):
            self.assertEqual(sum(result[b][field]["tp"] for b in scale.BINS), 1)
        self.assertEqual(result["<8"]["bucket_max"]["tp"], 1)
        self.assertEqual(result["8-16"]["bucket_max"]["tp"], 1)
        self.assertEqual(result["total"]["bucket_max"]["tp"], 1)

    def test_strictly_above_ninety(self):
        gt=[[i,0,i+10,10] for i in range(0,200,20)]
        report=frame(gt,[hit(b) for b in gt[:-1]])["total"]
        self.assertEqual(report["target_tp_90"],10)
        self.assertEqual(report["auto_front"]["missing_to_90"],1)

    def test_tiers_and_box_choice(self):
        truth = [[i,0,i+10,10] for i in range(0,100,20)]
        hits = [hit(truth[0]), hit(truth[1],"back"), hit(truth[2],"reject"),
                hit(truth[3],"review",detail=True),
                hit(truth[4],raw=[200,0,210,10])]
        result = frame(truth,hits)["total"]
        self.assertEqual([result[s]["tp"] for s in scale.STAGES], [3,4,3,2,4,4])
        self.assertEqual(result["auto_front"]["missing_to_90"],3)
        self.assertEqual(frame([truth[0]],[hit([0,0,5,10])])["total"]["fixed_max"]["tp"],1)

    def test_holdout_integrity_and_pooling(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            holdout = root/"holdout-all"
            pin = root/"review"/"pinned"
            pin.mkdir(parents=True)
            holdout.mkdir()
            test = {}
            box = [0,0,10,10]
            for i,cc in enumerate(scale.COUNTRIES):
                tmp = holdout/"frame.jpg"
                Image.new("RGB",(80+i,64)).save(tmp)
                key = hashlib.sha256(tmp.read_bytes()).hexdigest()
                tmp.rename(holdout/(key+".jpg"))
                test[cc]=[dict(sha=key,objects=[dict(box=box)])]
                (pin/(cc+".json")).write_text(json.dumps({key:[] if cc=="RO" else [hit(box)]}))
            (holdout/"test.json").write_text(json.dumps(test))
            report = scale.analyze(root,pin)
            json.dumps(report, allow_nan=False)
            self.assertEqual(report["countries"]["INT8"]["total"]["gt"],8)
            self.assertEqual(report["countries"]["INT8"]["total"]["primary"]["r"],1.)
            self.assertEqual(report["countries"]["RO"]["total"]["fixed_max"]["fn"],1)
            (holdout/(key+".jpg")).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                scale.analyze(root,pin)


if __name__ == "__main__":
    unittest.main()
