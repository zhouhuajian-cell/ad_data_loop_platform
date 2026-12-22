import sys, unittest, tempfile, hashlib
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_tags as tags
import frame_screen as fs


class Tags(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.p = self.root / "frame.jpg"
        self.p.write_bytes(b"test")
        self.cfg = dict(project="south", mode="object", policy="v1", detector="model", labels=["A", "B"])
        self.r = dict(
            path=str(self.p),
            asset_id="stable",
            sha256=hashlib.sha256(b"test").hexdigest(),
            hits=[dict(label=k, score=0.99, box=[1, 2, 3, 4]) for k in "AB"],
        )
        self.job = "a" * 32

    def decide(self, i, d, revision=0):
        tags.review(
            self.root,
            self.job,
            self.cfg,
            self.r,
            dict(slot=i, decision=d, revision=revision, reason="shadow"),
        )

    def find(self, state="human", labels=()):
        return tags.search(self.root, "south", labels, state)["items"]

    def test_review(self):
        for _ in range(2):
            tags.ingest(self.root, self.job, self.cfg, [self.r])
        self.assertEqual(len(self.find("candidate")), 1)
        self.decide(0, "yes")
        self.decide(1, "no")
        self.assertFalse(self.find(labels=["A", "B"]))
        self.assertEqual(self.find()[0]["asset_id"], "stable")
        self.assertEqual(self.find("rejected")[0]["tags"][1]["reason"], "shadow")
        self.assertEqual(len(tags.history(self.root, 1)), 2)
        with self.assertRaises(ValueError):
            self.decide(1, "yes")
        self.decide(1, "yes", 2)
        self.assertEqual(len(self.find(labels=["A", "B"])), 1)
        self.decide(1, "", 3)
        self.assertEqual(len(tags.history(self.root, 1)), 4)
        self.assertEqual(len(self.find("candidate")), 1)
        self.assertFalse(tags.search(self.root, "north")["items"])

    def test_calibration(self):
        h = dict(calibrated_probability=0.99, validated=True)
        with patch.dict(
            tags.CALIBRATED, {("v1", "model", k): 0.9 for k in ["A", "B", "三角警示牌", "减速带"]}
        ):
            for k in tags.MANUAL:
                self.assertFalse(tags.eligible(self.cfg, k, h))
            self.decide(0, "no")
            tags.ingest(
                self.root, "other", self.cfg, [dict(self.r, hits=[dict(x, **h) for x in self.r["hits"]])]
            )
            self.assertTrue(self.find("auto", ["B"]))
            self.assertFalse(self.find("auto", ["A"]))
            self.assertTrue(self.find("rejected", ["A"]))

    def test_changed_source(self):
        self.decide(0, "yes")
        paths = [str(self.p)]
        self.assertTrue(tags.confirmed_for_paths("south", paths, self.root))
        self.p.write_bytes(b"other")
        self.assertFalse(tags.confirmed_for_paths("south", paths, self.root))

    def test_skip_inference(self):
        self.decide(0, "yes")
        self.decide(1, "yes")
        job = self.root / ("b" * 32)
        job.mkdir()
        engine = Mock()
        cfg = dict(self.cfg, limit=0, stride=1, per_second=True)
        with patch.object(fs, "ROOT", self.root), patch.object(
            fs, "inputs", return_value=iter([])
        ), patch.object(fs, "Matcher", return_value=engine), patch.object(
            fs, "prefetched", return_value=[[(object(), self.r)]]
        ), patch.dict(
            sys.modules, {"mining_bridge": Mock(_dhash64=lambda im: 0)}
        ):
            fs.screen(job, cfg, dict(scanned=0, unreadable=0, duplicates=0))
        engine.match.assert_not_called()
        row = fs.load(job / "rows.json")[0]
        self.assertEqual([h["reused_from"] for h in row["hits"]], [self.job] * 2)

    def test_cursor(self):
        tags.ingest(self.root, self.job, self.cfg, [dict(self.r, path=str(i)) for i in range(40)])
        a = tags.search(self.root, state="candidate")
        b = tags.search(self.root, state="candidate", before=a["next"])
        self.assertEqual(len({r["id"] for r in a["items"] + b["items"]}), 40)
        self.assertEqual([t["n"] for t in a["stats"]], [40, 40])

    def test_correction_across_jobs(self):
        self.decide(0, "yes")
        tags.review(self.root, "other", self.cfg, self.r, dict(slot=0, revision=0, decision="no"))
        self.assertFalse(self.find("human"))
        hits = [self.r["hits"] + [dict(label="A", box=[5, 6, 7, 8])]]
        tags.filter_rejected(self.root, self.cfg, [(None, self.r)], hits)
        self.assertEqual([h["label"] for h in hits[0]], ["B", "A"])
        tags.review(self.root, "other", self.cfg, self.r, dict(slot=0, revision=2, decision=""))
        self.assertTrue(self.find("human"))

    def test_free_tag_not_reused_as_box(self):
        q = dict(action="tag_frame", label="A", decision="yes", revision=0)
        tags.review(self.root, self.job, self.cfg, self.r, q)
        self.assertEqual(len(self.find()), 1)
        self.assertFalse(tags.known(self.root, self.cfg))
        r = dict(self.r)
        tags.decorate(self.root, self.job, self.cfg, [r])
        self.assertEqual(r["manual_tags"], [dict(label="A", revision=1)])
        tags.review(self.root, self.job, self.cfg, self.r, dict(q, decision="", revision=1))
        self.assertFalse(self.find())
        self.assertFalse(self.find("candidate"))
        tags.review(self.root, self.job, self.cfg, self.r, q)
        self.assertEqual(len(self.find()), 1)
