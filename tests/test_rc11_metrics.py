import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import rc11_metrics as m


BOX = [0, 0, 10, 10]
OTHER = [20, 20, 30, 30]
CONFIG = {"generic": .89, "thresholds": {"AT": .92}}


def d(score, box=BOX):
    return dict(score=score, box=box)


def label(i, cc="RO", front=(BOX,), ignore=(), ad=(), rear=()):
    return dict(sha=f"{i:064x}", country=cc, labels=dict(
        front=list(front), ignore=list(ignore), ad=list(ad), rear=list(rear)))


def run(rows, cut=None):
    config = CONFIG if cut is None else {"generic": cut, "thresholds": {}}
    labels = {r["sha"]: r for r, _ in rows}
    predictions = {r["sha"]: dict(sha=r["sha"], detections=h) for r, h in reversed(rows)}
    return m.evaluate("native", labels, predictions, config)


class Matching(unittest.TestCase):
    def test_fixed_country_order_localization_and_negative(self):
        rows = [(label(1), [d(.89, OTHER)]), (label(2, "AT"), [d(.91999)]),
                (label(3, front=[]), [d(.91), d(1., OTHER)]), (label(4), [d(.89)])]
        data, frames = run(rows)
        self.assertEqual([r["sha"] for r in frames], [r["sha"] for r, _ in rows])
        self.assertEqual(frames[0]["image"], m.counts(0, 1, 1))
        self.assertEqual(frames[1]["box"], m.counts(0, 0, 1))
        self.assertEqual(frames[2]["empty_fp"], 1)
        self.assertEqual(frames[3]["box"], m.counts(1, 1, 1))
        self.assertEqual(data["micro"]["image"], m.counts(1, 3, 3))
        self.assertEqual(data["micro"]["box"], m.counts(1, 4, 3))
        self.assertIsNone(data["micro"]["threshold"])
        self.assertEqual(data["macro"]["image"], dict(p=1/3, r=.25, p_countries=1, r_countries=2))
        self.assertIsNone(data["countries"]["AT"]["box"]["p"])

    def test_ignore_area_keeps_hits_and_duplicates(self):
        labels = label(1, ignore=[[0, 0, 30, 30]])
        h = [d(1., OTHER), d(.96, [0, 0, 5, 10]), d(.94)]
        record, events = m.frame("native", labels, h, .89)
        self.assertEqual(record["ignored"], 1)
        self.assertEqual(record["box"], m.counts(1, 2, 1))
        self.assertEqual(len(events), 2)
        self.assertEqual(record["box75"], m.counts(1, 2, 1))
        self.assertEqual(record["box85"], m.counts(1, 2, 1))

    def test_ignore_does_not_make_a_prediction(self):
        rows = [(label(1, front=[], ignore=[OTHER]), [d(1., OTHER)])]
        data, frames = run(rows)
        self.assertEqual(frames[0]["empty_fp"], 0)
        self.assertEqual(frames[0]["image"], m.counts(0, 0, 0))
        self.assertEqual(data["micro"]["p95"], dict(image=None, box=None))

    def test_independent_matching_at_each_iou(self):
        # At .5 the first box occupies the only truth. At .75 only the second may match.
        rows, _ = m.rank(label(1)["labels"], [d(.92), d(.99, [0, 0, 6, 10])])
        self.assertEqual(m.match(rows, .5), [0, None])
        self.assertEqual(m.match(rows, .75), [None, 0])

    def test_ad_rear_and_sizes_use_different_denominators(self):
        big = [0, 0, 16, 16]
        small_prediction = [0, 0, 15, 15]
        odd = [20, 20, 170, 185]
        r = label(1, front=[big], ad=[odd], rear=[OTHER])
        h = [d(.9, small_prediction), d(.91, OTHER)]
        result = m.frame("native", r, h, .89)[0]
        self.assertEqual((result["ad_fp"], result["rear_fp"]), (1, 1))
        self.assertEqual(result["small16"]["n"], 0)
        self.assertEqual(result["small16"]["predicted"], 2)
        self.assertEqual(result["small16"]["fp"], 1)
        self.assertEqual(result["small24"]["r"], 1.)

    def test_group_privacy_and_absence(self):
        a = dict(source="/root/s1/001.jpg")
        b = dict(source="/root/s1/002.jpg")
        self.assertEqual(m.group_id("native", a), m.group_id("native", b))
        self.assertRegex(m.group_id("native", b), "^[0-9a-f]{64}$")
        self.assertIsNone(m.group_id("external", {}))


class PrecisionSweep(unittest.TestCase):
    def test_equal_scores_enter_as_a_block(self):
        rows = [(label(1), [d(.95)]), (label(2, front=[]), [d(.95)])]
        self.assertEqual(run(rows)[0]["micro"]["p95"], dict(image=None, box=None))
        more = [(label(i), [d(.95)]) for i in range(3, 21)]
        exact = run(rows+more)[0]["micro"]["p95"]
        self.assertEqual(exact["image"]["p"], .95)
        self.assertEqual(exact["box"]["predicted"], 20)

    def test_lower_cut_can_correct_a_wrong_only_frame(self):
        rows = [(label(1), [d(.1000000001), d(.999, OTHER)])]
        group = run(rows)[0]["micro"]
        self.assertEqual(group["image"]["fp"], 1)
        self.assertEqual(group["p95"]["image"]["threshold"], .1000000001)
        self.assertEqual(group["p95"]["image"]["predicted"], 1)
        self.assertEqual(group["p95"]["image"]["tp"], 1)
        self.assertIsNone(group["p95"]["box"])

    def test_precision_sweep_matches_brute_force_including_ties(self):
        rows = [(label(i, front=[] if i % 11 == 0 else [BOX, OTHER]),
                 [d(.99 if i % 11 else .4), d(.94 if i % 9 else .5, OTHER), d(.05)])
                for i in range(1, 36)]
        best = run(rows)[0]["micro"]["p95"]
        cuts = {x["score"] for _, h in rows for x in h}
        for key in ("image", "box"):
            options = [(v["r"], v["p"], cut) for cut in cuts
                       for v in [run(rows, cut)[0]["micro"][key]] if v["p"] >= .95]
            self.assertEqual((best[key]["r"], best[key]["p"], best[key]["threshold"]), max(options))

    def test_no_predictions_and_no_truth_are_separate(self):
        data, _ = run([(label(1), []), (label(2, "AT", []), [d(.93)])])
        self.assertIsNone(data["countries"]["RO"]["box"]["p"])
        self.assertEqual(data["countries"]["RO"]["box"]["r"], 0.)
        self.assertEqual(data["countries"]["AT"]["box"]["p"], 0.)
        self.assertIsNone(data["countries"]["AT"]["box"]["r"])


class Integrity(unittest.TestCase):
    def test_invalid_evidence(self):
        for item in (d(True), d(1.01), d(float("nan")), d(-.1), d(.9, [1, 1, 1, 3]),
                     d(.9, [0, False, 10, 20]), d(.9, [-2, 0, 2, 3]), {}, None):
            with self.subTest(item=item), self.assertRaises(ValueError):
                run([(label(1), [item])])
        with self.assertRaises(ValueError):
            run([(label(1), None)])

    def test_duplicates_missing_and_foreign_countries(self):
        r = label(1)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            m.indexed((json.dumps(r)+"\n")*2, "dupe")
        for invalid in ({}, {"wrong": {}},
                        {r["sha"]: dict(sha=r["sha"], country="AT", detections=[])}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                m.evaluate("native", {r["sha"]: r}, invalid, CONFIG)

    def test_baseline_replay_verifies_every_detection_not_only_totals(self):
        row = label(1)
        old = dict(row, rc10m=dict(scores=[.9], boxes=[BOX], ignored=0,
                                   matched=1, missed=[], fp=[], rear=0, ad=0))
        self.assertEqual(m.audit_old(row, old, [d(.9)]), 0.)
        with self.assertRaisesRegex(ValueError, "replay mismatch"):
            m.audit_old(row, old, [d(.9, [0, 0, 10, 9])])

    def test_files_are_pinned_and_old_runs_cannot_be_overwritten(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            truth, preds, cfg, out = root/"panel", root/"pred", root/"cc.json", root/"out"
            truth.mkdir()
            preds.mkdir()
            pins = {}
            for j, panel in enumerate(m.PANELS):
                r = label(j)
                path = truth / (panel+".jsonl")
                m.write_lines(path, [r])
                pins[panel] = hashlib.sha256(path.read_bytes()).hexdigest()
                m.write_lines(preds / path.name, [dict(sha=r["sha"], detections=[d(.89)])])
            manifest = truth / "panels.json"
            manifest.write_text(json.dumps({"panels": pins}), encoding="utf-8")
            cfg.write_text(json.dumps(CONFIG), encoding="utf-8")
            with patch.object(m, "PANEL_SHA", m.checked(manifest)[1]), \
                    patch.object(m, "COUNTRY_SHA", m.checked(cfg)[1]):
                result = m.run(truth, cfg, preds, out)
                self.assertEqual(json.loads((out/"summary.json").read_bytes()), result)
                frames = (out/"frames.jsonl").read_bytes()
                self.assertEqual(len(frames.splitlines()), 3)
                with (out/"metrics.csv").open(encoding="utf-8-sig", newline="") as f:
                    self.assertEqual(len(list(csv.DictReader(f))), 9)
                with self.assertRaises(FileExistsError):
                    m.run(truth, cfg, preds, out)
                self.assertEqual((out/"frames.jsonl").read_bytes(), frames)
                path.write_bytes(path.read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                    m.run(truth, cfg, preds, root/"drift")
                self.assertFalse((root/"drift/summary.json").exists())


if __name__ == "__main__":
    unittest.main()
