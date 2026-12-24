import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import scene_review as review
import scene_mining as mining
from scene_calibration import curve,inventory,scores
from perception_validation import digest
from test_scene_mining import example


class Review(unittest.TestCase):
    def test_trigger_bounds(self):
        e=dict(start=0,end=49,trigger=[8,12],keyframe=9)
        self.assertEqual(review.keyframes(e),[8,9,10,11,12])
        self.assertEqual(review.keyframes(dict(e,observed_frames=[8,9,12])),[8,9,12])
        self.assertEqual(review.keyframes(dict(e,trigger=[9,9])),[9])
        with self.assertRaises(ValueError):
            review.keyframes(dict(e,keyframe=13))

    def test_swapped(self):
        index=Mock()
        rec=example()
        index.get.return_value=rec
        e,=mining.mine_events(rec,dict(classes=["truck"]))
        judge=Mock(identity="model")
        with patch.object(review,"marked_frame",return_value=None):
            for second,expected in [([.1,.8,.1],"support"),([.8,.1,.1],"unclear")]:
                judge.vote.side_effect=[[.8,.1,.1],second]
                r=review.review_event(index,e,judge,"test")
                self.assertEqual(r["vote"],expected)
                self.assertFalse(r["calibrated"] or r["training_eligible"])
                self.assertEqual(r["status"],"review")
                self.assertEqual(len(r["review_frames"]),5)

    def test_gap(self):
        rec=example()
        track=rec["tracks"][0]
        del track[2]
        rule=dict(classes=["truck"],frames=5)
        self.assertFalse(mining.mine_events(rec,rule))
        hit,=mining.mine_events(rec,dict(rule,max_gap=1))
        self.assertEqual(hit["observed_frames"],[2,3,5,6,7])
        self.assertNotIn(4,review.keyframes(hit))
        track[2]["range_m"]=100
        for d in track:
            d.setdefault("range_m",10)
        self.assertFalse(mining.mine_events(rec,dict(rule,max_gap=1,max_m=50)))
        for gap in (-1,True,6):
            with self.assertRaises(ValueError):
                mining.mine_events(rec,dict(rule,max_gap=gap))

    def test_dt(self):
        track=[dict(frame=i,label="truck",box=[0,0,1,1]) for i in range(3)]
        positions={(i,"truck",(0,0,1,1)):[20-i,0] for i in (0,2)}
        mining._motion(track,[0,.2,.5],{},positions,max_gap=1)
        self.assertEqual(track[2]["relative_vx"],-4)
        self.assertNotIn("relative_vx",track[1])

    def test_sample_by_time_and_fallback(self):
        clip=example()
        clip["times"]=[0,.1,.29,.499,.52,.65,.77,.9,1.,1.1]
        self.assertEqual(mining.sampling_indices(clip),[0,4,8])
        self.assertEqual(list(mining.sampling_indices(dict(clip,times=None))),[0,5])

    def test_no_fake_threshold(self):
        y={"a":1,"b":0}
        self.assertEqual(curve(y,{"a":.1,"b":-.2})["threshold"],.1)
        self.assertIsNone(curve(y,{"a":None,"b":-.2})["threshold"])
        with self.assertRaises(ValueError):
            curve(y,{"a":.1})
        with self.assertRaises(ValueError):
            scores([dict(uid="a")],dict(clips={}))

    def test_frozen_session(self):
        rows=[dict(session="same",frames=[str(i)],video="v"+str(i),uid="id"+str(i),
                   split=name) for i,name in enumerate(("test","calibration"))]
        manifest=dict(rows=rows)
        with self.assertRaises(ValueError):
            inventory(manifest,digest(manifest))
        rows[1]["session"]="different"
        inventory(manifest,digest(manifest))
        with self.assertRaises(ValueError):
            inventory(manifest,"stale")

