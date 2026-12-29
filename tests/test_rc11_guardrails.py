"""Synthetic invariants for RC11 paired training and scoring, without server access."""
from collections import Counter
import importlib.util
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = str(Path(__file__).resolve().parents[1] / "tools")
sys.path.insert(0, TOOLS)
try:
    import rc11_common as common
    import rc11_forward as forward
    import rc11_mine as mine
    import rc11_schedule as schedule
    import rc11_train as train
    from rc11_split_audit import STAMP
finally:
    sys.path.remove(TOOLS)


def installed(*names):
    return all(importlib.util.find_spec(name) is not None for name in names)


class PairedControls(unittest.TestCase):
    def test_matching_preserves_one_positive_and_unique_sources(self):
        rows = {
            "a": dict(kind="full", size=[200, 100], sha="1", label_sha="a"),
            "b": dict(kind="full", size=[200, 100], sha="1", label_sha="b"),
            "c": dict(kind="full", size=[100, 200], sha="2", label_sha="c"),
            "d": dict(kind="negative", size=[100, 100], sha="3", label_sha="d"),
        }
        simulated = {
            name: dict(size=[400, 200], bbox=[.5, .5, .1, .2]) for name in ("sim_x", "sim_y")
        }
        source = {"a": b"0 .5 .5 .1 .2\n", "b": b"0 .5 .5 .1 .2\n",
                  "c": b"0 .5 .5 .6 .4\n0 .5 .5 .2 .1\n"}
        with patch.object(schedule, "verified", side_effect=lambda _, k: source[k]):
            controls = schedule.match_targets(rows, simulated, random.Random(10))
        self.assertEqual({rows[r]["sha"] for _, r, _, _ in controls}, {"1", "2"})
        self.assertEqual([idx for _, r, idx, _ in controls if r == "c"], [1])
        self.assertTrue(all(err == 0 for *_, err in controls))

    def test_country_polarity_and_no_recycled_sources(self):
        rows, measured = {}, []
        for cc in ("AT", "DE"):
            for neg in (True, False):
                for i, conf in enumerate((.9, .75, .1, .0)):
                    name = "%s-%d-%d" % (cc, neg, i)
                    rows[name] = dict(country=cc, sha=name, kind="negative" if neg else "full",
                                      negative_type="ad" if neg else None)
                    measured.append(dict(name=name, country=cc, negative=neg, conf=conf))
        with patch.object(schedule, "N_SIM", 8), patch.object(schedule, "N_NEG", 4):
            pairs = schedule.hard_controls(rows, measured, random.Random(10))
        self.assertEqual(len({x for p in pairs for x in p}), 16)
        for hard, control in pairs:
            self.assertEqual(rows[hard]["kind"], rows[control]["kind"])
            self.assertEqual(rows[hard]["country"], rows[control]["country"])

    def test_negative_pair_capacity_counts_distinct_source_keys(self):
        rows, measurements = {}, []
        for name, cc, source, conf in [
            ("pos1", "DE", "p1", .2), ("pos2", "DE", "p2", .8),
            ("neg1", "AT", "n1", .9), ("neg2", "AT", "n1", .8),
            ("neg3", "BR", "n2", .6), ("neg4", "BR", "n3", .1),
        ]:
            neg = name.startswith("neg")
            rows[name] = dict(country=cc, sha=source, kind="negative" if neg else "full",
                              negative_type="ad" if neg else None)
            measurements.append(dict(name=name, country=cc, negative=neg, conf=conf))
        with patch.object(schedule, "N_NEG", 1), patch.object(schedule, "N_SIM", 2):
            pairs = schedule.hard_controls(rows, measurements, random.Random(123))
        self.assertEqual(set(pairs), {("pos1", "pos2"), ("neg3", "neg4")})

    def test_controlled_one_factor_deltas_and_augmentation_indices(self):
        base = ["real_%d" % n for n in range(32768)]
        fillers = base[:24]
        hard = [("difficult%d" % i, "random%d" % i) for i in range(schedule.N_SIM)]
        sims = [("sim_%d" % i, "matched%d" % i, 2, 0.) for i in range(schedule.N_SIM)]
        first = schedule.construct(base, fillers, hard, sims, random.Random(1234))
        second = schedule.construct(base, fillers, hard, sims, random.Random(1234))
        self.assertEqual(first, second)
        self.assertEqual(set(first), set("ABCD"))
        for arm, order in first.items():
            self.assertEqual(len(order), schedule.STEPS * train.ACCUM)
            self.assertEqual([r[0] for r in order if r[2] == "core"], base + fillers)
            self.assertEqual(Counter(r[2] for r in order),
                             {"core": 32792, "target": 1060, "replay": 1060})
        for a, b, c, d in zip(*[first[k] for k in "ABCD"]):
            self.assertEqual({v[2] for v in (a, b, c, d)}, {a[2]})
            self.assertEqual(a == b and c == d, a[2] != "replay")
            self.assertEqual(a == c and b == d, a[2] != "target")
            if a[2] == "target":
                self.assertEqual((a[1], c[1]), (2, 0))

    def test_training_only_mining_excludes_tiny_and_edge_instances(self):
        tiny = [.3, .3, .02, .02]
        edge = [.10, .4, .2, .2]
        valid = [.5, .5, .4, .4]
        self.assertTrue(mine.mine_row("x", "AT", (100, 100), [tiny, edge], [])["excluded"])
        res = mine.mine_row("x", "AT", (100, 100), [tiny, valid], [[30, 30, 70, 70, .3, 0]])
        self.assertEqual((res["index"], res["conf"], res["iou"]), (1, .3, 1.))
        self.assertEqual(mine.mine_row("y", "AT", (100, 100), [], [])["conf"], 0)


class TrainingAndResume(unittest.TestCase):
    def test_context_never_enters_as_negative_or_full(self):
        sim = dict(kind="sim", bbox=[.5, .5, .1, .3], sha="a"*64, image_sha="b"*64)
        with patch.object(train, "verified", return_value=b"render"):
            self.assertEqual(train.read(sim, 0, "target"), (b"render", [sim["bbox"]]))
            for idx, slot in ((-1, "core"), (0, "core"), (0, "replay"), (1, "target")):
                with self.assertRaises(ValueError):
                    train.read(sim, idx, slot)
        gt = [[.2, .2, .1, .1], [.8, .8, .2, .2]]
        with patch.object(train, "read_real", return_value=(b"real", gt)):
            self.assertEqual(train.read(dict(kind="full"), 1, "target"), (b"real", [gt[1]]))
            self.assertEqual(train.read(dict(kind="full"), -1, "replay"), (b"real", gt))

    @unittest.skipUnless(installed("torch"), "needs CPU torch")
    def test_partial_soft_targets_have_zero_background_logit_gradient(self):
        import torch
        bce = train.PartialBCE(torch.nn.BCEWithLogitsLoss(reduction="none"))
        logits = torch.tensor([[[-.2], [.7], [1.6], [-.5]]], requires_grad=True)
        soft = torch.tensor([[[.0], [.81], [.0], [.45]]])
        loss = bce(logits, soft)
        loss.sum().backward()
        expected = (torch.sigmoid(logits.detach()) - soft) * (soft > 0)
        self.assertTrue(torch.allclose(logits.grad, expected))
        self.assertEqual(int(bce.assigned), 2)
        self.assertEqual(loss[soft == 0].count_nonzero().item(), 0)
        with self.assertRaises(ValueError):
            bce(logits.expand(2, -1, -1), soft.expand(2, -1, -1))

    @unittest.skipUnless(installed("cv2", "numpy", "torch"), "needs CPU image dependencies")
    def test_resuming_dataset_uses_absolute_augmentation_position(self):
        import cv2
        import numpy as np
        data = np.full((50, 100, 3), [200, 90, 80], np.uint8)
        ok, jpg = cv2.imencode(".jpg", data)
        self.assertTrue(ok)
        order = [("train", -1, "core")] * 10
        with patch.object(train, "read", return_value=(jpg.tobytes(), [[.5, .5, .2, .4]])):
            args = ({"train": {}}, order, 123, 2)
            a = train.Images(*args, 0, 96)[7]
            b = train.Images(*args, 6, 96)[1]
        self.assertEqual(a[0], 7)
        self.assertEqual(a[0], b[0])
        self.assertTrue(np.array_equal(a[1].numpy(), b[1].numpy()))
        self.assertEqual(a[1].shape, (3, 64, 96))
        self.assertTrue(np.allclose(b[2].numpy(), [[.5, .5, .2, .3]]))

    def test_learning_rate_update_axis(self):
        n = 3 * schedule.STEPS
        rates = [train.rate(step) for step in range(n)]
        self.assertEqual(n, 3273)
        self.assertAlmostEqual(max(rates), train.LR)
        self.assertAlmostEqual(rates[-1], train.LR * .14)
        warm = train.HYP["warmup_updates"]
        self.assertTrue(all(a < b for a, b in zip(rates[:warm-1], rates[1:warm])))
        self.assertTrue(all(a >= b for a, b in zip(rates[warm:], rates[warm+1:])))

    def test_evidence_replay_requires_identical_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "stamp.json"
            common.save(path, {"ok": 1})
            self.assertEqual(path.read_bytes(), b'{"ok": 1}\n')
            common.save(path, {"ok": 1})
            with self.assertRaises(ValueError):
                common.save(path, {"ok": 0})
            self.assertEqual(json.loads(path.read_bytes()), {"ok": 1})

    def test_forward_replay_requires_same_output_and_seed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "native.jsonl"
            row = dict(sha="a"*64, detections=[])
            forward.write_jsonl(path, [row])
            saved = path.read_bytes()
            forward.write_jsonl(path, [row])
            self.assertEqual(json.loads(saved), row)
            with self.assertRaises(ValueError):
                forward.write_jsonl(path, [dict(row, sha="b"*64)])
            self.assertEqual(path.read_bytes(), saved)
            with self.assertRaises(ValueError):
                forward.detector(-1, "M", False)

    def test_exclusion_compares_original_render_and_eval_aliases(self):
        real = {"1": {"sha": "train", "image_sha": "crop"}}
        sim = {"2": {"sha": "source", "image_sha": "render"}}
        blind_table = ["blind%d" % i for i in range(600)]
        with patch.object(common, "verified", return_value=json.dumps(blind_table).encode()) as read, \
             patch.object(common, "read_panel") as panel:
            for field, value in (("source_sha", "render"), ("pixel_sha", "source"),
                                 ("sha", "crop"), ("source_sha", "train")):
                panel.return_value = [{field: value}]
                with self.assertRaises(ValueError):
                    common.check_exclusion(real, sim)
            panel.return_value = []
            self.assertEqual(common.check_exclusion(real, sim), 600)
            self.assertEqual(read.call_args[0][1], STAMP["blind_digest_list"])
            with self.assertRaises(ValueError):
                common.check_exclusion(real, {"2": {"sha": "blind1", "image_sha": "new"}})


if __name__ == "__main__":
    unittest.main()
