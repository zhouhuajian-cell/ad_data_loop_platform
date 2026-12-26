import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/"tools"),str(root/"dashboard")]
import fine35
import tsr_face_review as review


class SignFaces(unittest.TestCase):
    def test_rear_requires_review(self):
        meta=[0,0,25,25,.02,35,False]
        self.assertEqual(review.decision([.01,.9,.01,.01],meta),"back_suspect")
        self.assertEqual(review.decision([.8,.02,.01,.02],meta),"front")
        meta[-1]=True
        self.assertEqual(review.decision([.9,.02,.01,.02],meta),"artifact")

    def test_mixed_frame_does_not_leak_to_sim(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)/"frame_screen"/"job"
            d.mkdir(parents=True)
            hits=[dict(label="sign",score=.9,box=[n,0,n+10,20]) for n in (20,50,80,110)]
            row=dict(path="path",width=150,height=100,sha256="abc",hits=hits)
            raw=json.dumps([row])
            (d/"rows.json").write_text(raw)
            k=review.key(row)
            with sqlite3.connect(d/"sign-faces.sqlite3") as db:
                db.execute("create table meta(name,payload)")
                db.execute("insert into meta values('binding',?)",(json.dumps(["job"]),))
                db.execute("create table evidence(id,boxes,vectors)")
                db.execute("insert into evidence values(?,?,?)",(k,json.dumps([h["box"]+[0,0,False] for h in hits]),
                           np.zeros((4,1152),np.float16).tobytes()))
            db.close()
            labels=dict(job="job",train=[dict(key=k,index=i,kind=v) for i,v in enumerate(review.LABELS)])
            (d/"labels.json").write_text(json.dumps(labels))
            review.apply(d,d/"labels.json",d/"work",publish=True)
            pool=json.loads(next((Path(tmp)/"clean_pools").glob("*.json")).read_bytes())
            self.assertTrue(pool["review_only"])
            slots=pool["items"][0]
            self.assertEqual(slots["boxes"],[dict(box=hits[1]["box"],source_index=1,label="Other",subtype="back")])
            self.assertEqual(len(slots["protected"]),3)
            with sqlite3.connect(d/"fine35-2.sqlite3") as db:
                db.execute("create table metadata(name,value)")
                db.execute("create table predictions(id,result)")
                binding=dict(job="job",version="v",classes={str(n):str(n) for n in range(35)},
                             detector="x",review_only=True)
                db.execute("insert into metadata values('binding',?)",(json.dumps(binding),))
                db.execute("insert into predictions values(?,?)",(k,json.dumps([
                    dict(fine_code="0",fine_id=0,review_box=h["box"],fine_model="v") for h in hits])))
            db.close()
            for label,expected in [("",[0]),(fine35.BACK,[1]),(fine35.NOISE,[2,3])]:
                data=json.loads(raw)
                state={"config":{"tsr_route":{"sha256":"x"}}}
                fine35.attach(d,state,data,label)
                self.assertEqual([h["source_index"] for h in data[0]["hits"]],expected)
                self.assertEqual(state["faces"]["counts"][""]["boxes"],1)
            self.assertEqual((d/"rows.json").read_text(),raw)
