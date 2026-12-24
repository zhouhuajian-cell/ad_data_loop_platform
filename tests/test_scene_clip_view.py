import json
from pathlib import Path
import sqlite3
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import scene_clip_view as view


def sample():
    return dict(tags={"objects":["大车"]},frames=[dict(readable=True) for _ in range(8)],
                tracks=[[dict(label="truck",score=.8,frame=i,box=[.40,.35,.60,.65]) for i in range(5)]])


class TruckReview(unittest.TestCase):
    def test_tag_and_continuity(self):
        clip=sample()
        result=view.truck_focus(clip)
        self.assertTrue(result["priority"])
        self.assertEqual(result["span"],[0,4])
        clip["tags"]["objects"]=["小车"]
        self.assertFalse(view.truck_focus(clip)["priority"])
        clip["tags"]["objects"]=["大车"]
        clip["tracks"][0][2]["label"]="bus"
        self.assertFalse(view.truck_focus(clip)["priority"])

    def test_truck_frame_not_largest_vehicle(self):
        clip=sample()
        clip["tracks"][0][0].update(label="car",score=.99)
        clip["tracks"][0][3]["score"]=.96
        self.assertEqual(view.truck_focus(clip)["frame"],3)
        for d in clip["tracks"][0]:
            d.update(x_m=7,y_m=5)
        self.assertFalse(view.truck_focus(clip)["priority"])
        for d in clip["tracks"][0]:
            d.update(label="car")
        self.assertNotIn("frame",view.truck_focus(clip))

    def test_membership_and_retention(self):
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        hits=[dict(uid=str(i),code="back_truck",keyframe=7,
                   truck_focus=dict(priority=i==0,tagged=i<2,frame=3)) for i in range(3)]
        original=json.dumps(hits)
        for tier,count in [("priority",1),("tagged",2),("all",3)]:
            scope=dict(truck=True,hits=hits,tier=tier)
            lookup=view.bind(c,scope)
            self.assertEqual(len(lookup),count)
            self.assertEqual(lookup["0"]["display_frame"],3)
            self.assertEqual(lookup["0"]["keyframe"],7)
            self.assertEqual(c.execute("SELECT count(*) FROM scene_members").fetchone()[0],count)
            c.execute("DROP TABLE scene_members")
        self.assertEqual(json.dumps(hits),original)
