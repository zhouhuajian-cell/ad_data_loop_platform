import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_screen as fs


class TestPageReview(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = patch.object(fs, "ROOT", Path(temp.name))
        root.start()
        self.addCleanup(root.stop)
        self.d = fs.job("a"*32)
        self.d.mkdir()
        fs.dump(self.d/"status.json", dict(state="review", config=dict(labels=["A","B","C"])))
        fs.dump(self.d/"rows.json", [dict(sha256=str(i), hits=[dict(label=k) for k in
                ("AB" if i in (0,16) else "A")]) for i in range(17)])
        fs.dump(self.d/"approved.json", ["1"])
        fs.dump(self.d/"excluded.json", ["2"])

    def test_sample(self):
        import json
        rows = [(str((v,i)),json.dumps(dict(video_source=dict(video_path=v,timestamp=i/10))))
                for v in ("one","two") for i in range(0,20,5)]
        self.assertEqual(list(fs.sample_project(rows)),[p for p,_ in rows[::2]])
        self.assertEqual(list(fs.sample_project((i,None) for i in range(21))),[0,10,20])

    def test_filter_counts(self):
        s = fs.detail(self.d, 1, "B")
        self.assertEqual(s["label_counts"], {"A":17, "B":2, "C":0})
        self.assertEqual(s["filtered"], 2)
        self.assertEqual(fs.detail(self.d, 1, "C")["rows"], [])

    def test_score_before_paging_or_review_priority(self):
        rows = fs.load(self.d/"rows.json")
        for i,row in enumerate(rows):
            row.update(score=i/20, rank_score=1-i/20)
            row["hits"][0]["priority"] = i < 8
        fs.dump(self.d/"rows.json",rows)
        first,second = (fs.detail(self.d,p) for p in (1,2))
        self.assertEqual([r["sha256"] for r in first["rows"]+second["rows"]],
                         list(map(str,range(16,-1,-1))))
        self.assertEqual(first["next_images"], ["1","0"])
        self.assertEqual(second["previous_image"],"2")
        self.assertEqual([r["sha256"] for r in fs.detail(self.d,1,"B")["rows"]],["16","0"])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux review locks")
    def test_page(self):
        req = dict(id=self.d.name, action="approve_page", page=1, filter_label="B", pending=["0","16"])
        self.assertEqual(fs.command(req)["confirmed"], 3)
        with self.assertRaises(ValueError):
            fs.command(req)
        with self.assertRaises(ValueError):
            fs.command(dict(req, filter_label="", pending=["15"]))
        s = fs.command(dict(req, filter_label="", pending=list(map(str,range(3,15)))))
        self.assertEqual((s["confirmed"], s["excluded"]), (15, 1))
        self.assertNotIn("15", fs.load(self.d/"approved.json"))
        self.assertEqual(len(fs.approved_rows(self.d)),15)
