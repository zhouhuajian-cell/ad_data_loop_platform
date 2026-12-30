import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from scene_group_link import support,keep_candidate


def row(ts,count=5,offset=0):
    return [dict(score=.8,world_xy=[offset+i,0],lidar_points=10,obs_ts=ts,
                 box=[i*.05,.4,i*.05+.03,.5]) for i in range(count)]


class GroupTests(unittest.TestCase):
    def test_persistent(self):
        self.assertEqual(support([row(0),row(.1,offset=.08)]),5)
        self.assertEqual(support([row(0),row(.1,4)]),4)

    def test_unique(self):
        self.assertEqual(support([row(0),row(.1,1)*5]),1)

    def test_no_pose(self):
        self.assertEqual(support([row(0),[dict(score=.9)]]),0)

    def test_teleport(self):
        self.assertEqual(support([row(0),row(.1,offset=10)]),0)
        self.assertEqual(support([row(0),row(3)]),0)

    def test_depth_split(self):
        a,b=row(0),row(.1)
        for group in (a,b):
            group[-1]["world_xy"][0]+=15
        self.assertEqual(support([a,b]),4)
    def test_supplement_only(self):
        from scene_group_link import keep_candidate
        self.assertTrue(keep_candidate(True,False,[]))
        self.assertFalse(keep_candidate(False,True,[]))
        self.assertFalse(keep_candidate(False,True,[row(0,4),row(.1,4)]))
        self.assertTrue(keep_candidate(False,True,[row(0),row(.1)]))
        self.assertFalse(keep_candidate(False,False,[row(0),row(.1)]))
