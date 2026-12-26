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
        return grade(dict(score=.9,box=box or [10,10,40,40],face_kind=kind,class_gap=lead,rear_margin=1 if kind=="rear" else -1,
                          face_margin=lead if kind=="front" else -lead,sign_policy=VERSION,
                          detail=detail,label="traffic sign",country="DE",tsr_release="c"*64),self.policy)

    def test_front_and_abstentions(self):
        auto=self.hit("front",.4)
        small=self.hit("front",.4,True)
        dubious=self.hit("ad",.05)
        ambig=self.hit("rear",.1)
        for h in [small,dubious,ambig,self.hit("front",.01)]:
            self.assertEqual(h["decision"],"review")
            self.assertTrue(h["needs_review"])
            self.assertFalse(h["priority"])
            self.assertFalse(usable(h))
            self.assertFalse(frame_tags.eligible({},"warning",h))
        back=self.hit("rear",.72)
        self.assertEqual(back["fine_code"],"Other")
        self.assertTrue(back["simulation_only"])
        all_hits=[small,back,auto,self.hit("ad",.9),self.hit("junk",.6),ambig,dubious]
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

    def test_metal_detector_restricts_neutral_boards(self):
        import numpy as np
        from tsr_v4_faces import FaceVerifier
        f=FaceVerifier.__new__(FaceVerifier)
        f.rear=np.array([0.,.8],dtype=np.float32)
        f.floor=.5
        f.encoder=SimpleNamespace(encode=lambda crops:np.ones((2,1)))
        f.params={"mean":np.array([0.]),"coef":np.ones((2,4))}
        image=np.full((70,100,3),100,dtype=np.uint8)
        image[:,50:,:]=[0,0,255]
        gray=self.hit("front",.8,box=[3,10,40,55])
        red=self.hit("front",.8,box=[51,10,95,50])
        f.predict(image,[gray,red])
        gray["rear_margin"]=.8
        self.assertEqual(grade(gray,self.policy)["decision"],"review")
        self.assertEqual(grade(red,self.policy)["decision"],"front")
        self.assertEqual(select([gray,red],self.policy,include_review=False),[red])

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux job locking")
    def test_review_is_not_a_page_approval(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(fs,"ROOT",Path(tmp)):
            job=fs.job("f"*32)
            job.mkdir()
            cfg=dict(mode="object",target="TSR",labels=["traffic sign"],project="P",
                     tsr_route=dict(policy="test"))
            fs.dump(job/"status.json",dict(state="review",config=cfg))
            key="8"*64
            fs.dump(job/"rows.json",[dict(sha256=key,path="/DE/1.jpg",hits=[self.hit("front",.13)])])
            fs.dump(job/"approved.json",[])
            yes=dict(id=job.name,action="review",sha256=key,decision="yes")
            with self.assertRaises(ValueError):
                fs.command(dict(id=job.name,action="approve_page",pending=[key]))
            with self.assertRaises(ValueError):
                fs.command(yes)
            with patch.object(fs,"verified_source",return_value=b"checked"):
                fs.command(dict(yes,action="tag_hit",revision=0,slot=0))
                self.assertEqual(fs.command(yes)["confirmed"],1)
                fs.command(dict(yes,action="tag_hit",revision=1,slot=0,decision=""))
            self.assertEqual(fs.load(job/"approved.json"),[])
