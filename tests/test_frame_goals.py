import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_screen as fs


class Goals(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.cfg = dict(labels=["A", "B"], mode="object", limit=0, stride=1, goals={"A":1,"B":2})
        self.state = dict(scanned=0, unreadable=0, duplicates=0, state="running")

    def test_validation(self):
        for bad in ({"A":1}, {"A":1,"B":False}, {"A":1,"B":0}, {"A":1,"B":1.5}):
            with self.assertRaises(ValueError):
                fs.validated_goals(self.cfg,dict(goals=bad))
        with self.assertRaises(ValueError):
            fs.validated_goals(dict(self.cfg,limit=500),dict(goals=self.cfg["goals"]))
        self.assertEqual(fs.validated_goals(self.cfg,self.cfg),self.cfg["goals"])
        self.assertFalse(fs.goal_reached({},{}))

    def mine(self,batches):
        matcher=Mock()
        matcher.match.side_effect=lambda images: [[dict(label=k,score=.8) for k in im[1]] for im in images]
        def feed(*args):
            for batch in batches:
                yield [None if a is None else (a,dict(sha256=str(a[0]))) for a in batch]
        with patch.object(fs,"Matcher",return_value=matcher), patch.object(fs,"prefetched",feed), \
                patch.dict(sys.modules,{"mining_bridge":Mock(_dhash64=lambda im:im[0])}):
            fs.screen(self.folder,self.cfg,self.state)
        return fs.load(self.folder/"rows.json")

    def test_goals_dedup_and_exact_stop(self):
        rows=self.mine([[(1,"AAB"),None,(1,"B"),(3,"B"),(255,"A")],[(65535,"AB"),(888,"B")]])
        self.assertEqual(self.state["finish_reason"],"goal")
        self.assertEqual(self.state["scanned"],6)
        self.assertEqual(self.state["unreadable"],1)
        self.assertEqual(self.state["duplicates"],2)
        self.assertEqual(self.state["candidate_counts"],{"A":1,"B":2})
        self.assertEqual(len(rows),2)
        self.assertEqual([h["label"] for h in rows[-1]["hits"]],["B"])
        self.assertEqual(fs.load(self.folder/"approved.json"),[])

    def test_exhausted(self):
        self.mine([[(1,"A"),(255,"A")],[(65535,"")]])
        self.assertEqual(self.state["finish_reason"],"exhausted")
        self.assertEqual(self.state["candidate_counts"],{"A":1,"B":0})
        self.assertEqual(self.state["scanned"],3)

    def test_all(self):
        self.cfg.update(goals={})
        rows=self.mine([[(1,"A")],[(255,"A"),(65535,"B")]])
        self.assertEqual(len(rows),3)
        self.assertEqual(self.state["finish_reason"],"exhausted")

    def test_out_of_order(self):
        rows=[(i,json.dumps({"video_source":{"video_path":"one","timestamp":i}}))
              for i in [120,1,1.5,65,0,120.5,2]]
        self.assertEqual(list(fs.sample_project(rows)),[120,1,65,0,2])
