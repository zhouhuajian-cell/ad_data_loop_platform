import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools import ro_blind_eval as ev


BOX = [0, 0, 10, 10]
PRED = dict(box=BOX, score=.95)


def synthetic():
    strata, by_id, annotations, check, items = [], {}, {}, {}, {}
    for i in range(20):
        hit = i < 10
        n = (818 + (i < 7)) if hit else (1275 + (i < 15))
        cell = dict(batch=str(i % 10), candidate=hit, population=n,
                    sampled=30, weight=n/30, probability=30/n)
        strata.append(cell)
        for j in range(30):
            k = i*30+j
            uid = f"{k+30000:064x}"
            by_id[uid] = cell
            check[uid] = dict(sha=f"{k:064x}", hit=hit, cache_verified=True)
            annotations[uid] = dict(status="positive", boxes=[BOX], ignore=[])
    for k in range(8187):
        sha = k if k < 300 else k+300
        items[str(k)] = dict(image_sha256=f"{sha:064x}", width=1920, height=1080,
                             boxes=[PRED]*(2+(k < 3082)), score=.95)
    summary = dict(state="review", planned=24715, scanned=24715, matched=10091,
                   excluded=1904, available=8187, task_id="test", model="demo", cut=.89)
    return (dict(ids=list(by_id), annotations=annotations, frozen=True, revision=1),
            dict(strata=strata, by_id=by_id, per_cell=30, excluded=3773),
            check, dict(items=items, summary=summary))


class BlindTest(unittest.TestCase):
    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            cmd = [sys.executable, "-B", ev.__file__, "--repeats", "100",
                   "--model", "demo", "--task", "test"]
            for name, obj in zip(("frozen", "design", "check", "evidence"), synthetic()):
                path = Path(folder)/name
                path.write_text(json.dumps(obj), encoding="utf8")
                cmd.extend(["--"+name, str(path)])
            result = json.loads(subprocess.check_output(cmd))
            self.assertAlmostEqual(result["image"]["tp"], 8187)
            self.assertAlmostEqual(result["image"]["recall"]["value"], 8187/20942)
            self.assertAlmostEqual(result["box"]["precision"]["value"], 1/3)
            self.assertEqual(result["image"]["precision"]["ci95"], [1, 1])

    def test_matching(self):
        row = dict(boxes=[BOX], ignore=[BOX])
        half = dict(box=[0, 0, 5, 10], score=.9)
        self.assertEqual(ev.counts(row, [half, PRED]), (1, 0, 0, 1, 1, 0))
        self.assertEqual(ev.counts(row, [half]), (1, 0, 0, 1, 0, 0))
        wrong = dict(box=[20, 20, 30, 30], score=.9)
        self.assertEqual(ev.counts(row, [wrong]), (0, 1, 1, 0, 1, 1))
        self.assertEqual(ev.counts(dict(boxes=[], ignore=[BOX]), [PRED]), (0,)*6)

    def test_bootstrap(self):
        data = [(2, [(1, 0, 0)*2, (0, 1, 0)*2]), (1, [(0, 1, 0)*2])]
        out = ev.report(data, 100, 42)
        self.assertEqual(out, ev.report(data, 100, 42))
        self.assertEqual(out["image"]["precision"]["ci95"], [0, .8])
        self.assertIsNone(out["box"]["recall"]["ci95"])
        self.assertIsNone(ev.report(data[1:], 100, 42)["image"]["recall"]["value"])

    def test_reject(self):
        state, design, check, evidence = synthetic()
        uid = state["ids"][0]
        row = state["annotations"][uid]
        for obj, key, value in [
            (state, "frozen", False), (state, "ids", state["ids"][:-1]),
            (row, "status", "uncertain"), (row, "boxes", []),
            (row, "ignore", [[0, False, 5, 5]]), (row, "boxes", [[0, 1, 1921, 3]]),
            (design["strata"][0], "weight", 1), (check[uid], "hit", False),
            (check[uid], "sha", "f"*64), (check[uid], "cache_verified", False),
            (evidence["summary"], "task_id", "wrong"), (evidence["items"]["0"], "boxes", [PRED]),
        ]:
            old = obj[key]
            obj[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                ev.groups(state, design, check, evidence, "test", "demo")
            obj[key] = old
