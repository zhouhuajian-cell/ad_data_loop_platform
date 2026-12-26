"""Tier separation all the way from decision to release and simulation pool."""
import json
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_v4 import grade,select,VERSION,NEGATIVE_GAPS
from tsr_production import usable
from tsr_rollout import reasons
import frame_screen as fs
import frame_tags


class Graded(unittest.TestCase):
    def setUp(self):
        self.policy=dict(primary_margin=.32, detail_margin=.45,detail_threshold=.75,negative_gaps=NEGATIVE_GAPS)

    def hit(self,kind,lead,detail=False,box=None):
        return grade(dict(score=.9,box=box or [10,10,40,40],face_kind=kind,class_gap=lead,
                          face_margin=lead if kind=="front" else -lead,sign_policy=VERSION,
                          detail=detail,label="traffic sign",country="DE",tsr_release="c"*64),self.policy)

    def test_front_and_abstentions(self):
        auto=self.hit("front",.4)
        small=self.hit("front",.4,True)
        dubious=self.hit("ad",.05)
        ambig=self.hit("rear",.4)
        for h in [small,dubious,ambig,self.hit("front",.01)]:
            self.assertEqual(h["decision"],"review")
            self.assertTrue(h["needs_review"])
            self.assertFalse(h["priority"])
            self.assertFalse(usable(h))
            self.assertFalse(frame_tags.eligible({},"warning",h))
        back=self.hit("rear",.72)
        self.assertEqual(back["fine_code"],"Other")
        self.assertTrue(back["simulation_only"])
        all_hits=[small,back,auto,self.hit("ad",.9),self.hit("junk",.26),ambig,dubious]
        self.assertEqual(select(all_hits,self.policy),[auto,small,ambig,dubious])
        self.assertEqual(select(all_hits,self.policy,include_review=False),[auto])
        self.assertTrue(usable(auto))
        self.assertFalse(usable(back))
        with self.assertRaises(ValueError):
            select([dict(auto,sign_policy="stale")],self.policy)

    def test_frame_review_required(self):
        row=dict(hits=[self.hit("front",.13),self.hit("front",.8)])
        self.assertTrue(fs.sign_review_pending(row))
        row["hits"][0]["review"]="no"
        self.assertFalse(fs.sign_review_pending(row))
        row["hits"][1]["review"]="no"
        self.assertTrue(fs.sign_review_pending(row))
        row["hits"][0]["review"]="yes"
        self.assertFalse(fs.sign_review_pending(row))
        self.assertFalse(fs.sign_review_pending(dict(hits=[dict(label="old")])))

    def test_pool_only_frame_and_mixed_frame_resume(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"frame_screen"
            folder=root/("d"*32)
            cfg={"tsr_route":{"country_pins":{"DE":"c"*64}}}
            back=self.hit("rear",.95)
            image=Image.new("RGB",(128,128))
            for i,hits in enumerate([[back],[back,self.hit("front",.11,box=[60,60,100,100])]]):
                meta=dict(path=str(i)+".jpg",sha256=str(i)*64)
                fs.stage_backs(folder,cfg,image,meta,hits)
            status={}
            with patch.object(fs,"ROOT",root):
                for _ in range(2):
                    fs.finish_backs(folder,cfg,status)
            paths=list((root.parent/"clean_pools").glob("*.json"))
            self.assertEqual(len(paths),1)
            pool=json.loads(paths[0].read_bytes())
            self.assertEqual(pool["box_count"],2)
            self.assertEqual(pool["items"][1]["protected"],[[60,60,100,100]])
            self.assertTrue(pool["review_only"])
            self.assertFalse(pool["training_eligible"])

    def test_replay_not_enough_for_release(self):
        bundle=SimpleNamespace(pin="a",data=dict(routes={"DE":dict(detector="v4")},v4=dict(version=VERSION)))
        for row in [dict(),dict(graded=True,scope="review"),dict(graded=False,scope="auto_front")]:
            self.assertIn("review_not_automatic",reasons(bundle,"DE",
                dict(country="DE",release="a",frozen_sha256="f",metrics=row)))
