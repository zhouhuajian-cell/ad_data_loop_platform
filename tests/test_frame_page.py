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
