from pathlib import Path
import sys
import unittest
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from scene_mining import mine_events
from scene_review import review_event
from scene_truck import QUESTION
from test_scene_mining import example


class Truck(unittest.TestCase):
    def test_weak_vehicle_is_a_candidate_only(self):
        c=example()
        c.update(tracks=[],vehicle_proposals=[dict(frame=0,label="truck",score=.25,box=[.35,.4,.5,.47])])
        e,=mine_events(c,{"code":"back_truck"})
        self.assertIn("weak_vehicle",e["routes"])
        self.assertEqual(e["trigger"],[0,2])
        self.assertEqual(e["status"],"review")
        self.assertFalse(e["training_eligible"])

    def test_legacy_and_alternative_sources(self):
        c=example()
        c["presets"]=[dict(code="back_truck",frames=[2,3,4],tracks=[0])]
        e,=mine_events(c,dict(code="back_truck"))
        self.assertIn("legacy",e["routes"])
        self.assertIn("truck",e["routes"])
        c["presets"]=[]
        for d in c["tracks"][0]:
            d.update(raw_label="car",label="car",box=[.45,.42,.54,.5])
        e,=mine_events(c,dict(code="back_truck"))
        self.assertIn("corridor_vehicle",e["routes"])
        c["tracks"]=[]
        self.assertEqual(mine_events(c,dict(code="back_truck")),[])

    def test_only_truck_uses_semantic_order(self):
        c=example()
        idx=Mock()
        idx.get.return_value=c
        e,=mine_events(c,dict(code="back_truck"))
        judge=Mock(identity="test")
        with patch("scene_review.marked_frame",return_value=None):
            judge.vote.side_effect=[[.9,.1,0],[.1,.9,0]]
            out=review_event(idx,e,judge,"ignored")
        self.assertEqual(out["vote"],"support")
        self.assertEqual(out["description"],QUESTION)
        self.assertTrue(judge.vote.call_args.kwargs["semantic"])
        self.assertTrue(judge.vote.call_args.kwargs["swap"])
        self.assertFalse(out["training_eligible"])

