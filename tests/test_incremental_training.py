import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import model_feedback as feedback
import incremental_training as trainer
import incremental_models as models
import assess_incremental as validation
from perception_validation import digest,read_json


def record(i,split="train"):
    key=hashlib.sha256(str(i).encode()).hexdigest()
    return dict(sha256=key,split=split,event=str(i),group=str(i),reviewer="test",
                truth={"back_truck":i%2},baseline=i%2)


def clip_inputs():
    return [dict(index=i,readable=True,objects=[dict(label="car",box=[.2,.4,.3,.6],score=.8)],
                 source_sha256=digest(i)) for i in range(6)]


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.job="f"*32
        (self.root/self.job).mkdir()
        trainer.atomic(self.root/self.job/"config.json",dict(mode="object"))
        self.profile=dict(family="temporal",threshold=.5,label="back_truck",lr=.001,epochs=1)
        self.identity=dict(profile=self.profile)


class Feedback(Fixture):
    def test_no_implicit_negatives_or_duplicate_reviews(self):
        row=dict(sha256=digest("a"),path="/video.mp4/.ad-ref-v1/v/5/x.jpg")
        body=dict(label="car",decision="save",complete=True,boxes=[],revision=0)
        for change in ({},{"complete":False},{"boxes":[[0,.4,1,1.1]]},{"boxes":[[.3,0,.2,.4]]}):
            with self.assertRaises(ValueError):
                feedback.boxes(self.root,self.job,row,dict(body,**change))
        body.update(boxes=[[0,.1,.4,.6]])
        rev=feedback.boxes(self.root,self.job,row,body)
        with self.assertRaises(ValueError):
            feedback.boxes(self.root,self.job,row,body)
        profile=dict(family="yolo",label="car")
        self.assertFalse(trainer.collect(profile,self.root,{row["sha256"]}))
        found=trainer.collect(profile,self.root,set())
        self.assertEqual(found[0]["group"],"/video.mp4")
        self.assertEqual(found[0]["truth"]["car"],body["boxes"])
        rev=feedback.boxes(self.root,self.job,row,dict(body,decision="absent",boxes=[],absent=True,revision=rev))
        self.assertEqual(trainer.collect(profile,self.root,set())[0]["truth"]["car"],[])
        feedback.boxes(self.root,self.job,row,dict(body,decision="withdraw",revision=rev))
        self.assertFalse(trainer.collect(profile,self.root,set()))

    def test_temporal_source_and_revision(self):
        frames=clip_inputs()
        event=dict(label="back_truck",decision="no",revision=0,start=0,end=4)
        clip=dict(src_hash="a",video="vid")
        data=zlib.compress(json.dumps(dict(detection=dict(frames=frames))).encode())
        rev=hashlib.sha256(data+b"{}").hexdigest()
        with self.assertRaises(ValueError):
            feedback.event(self.root,self.job,clip,rev,frames,dict(event,end=1))
        feedback.event(self.root,self.job,clip,rev,frames,event)
        db=sqlite3.connect(self.root/"clips.db")
        self.addCleanup(db.close)
        db.executescript("CREATE TABLE clips(id,src_hash,video,active); CREATE TABLE evidence_records(id,source_hash,evidence,confirmed,context);")
        db.execute("INSERT INTO clips VALUES(?,?,?,1)",(self.job,"a","vid"))
        db.execute("INSERT INTO evidence_records VALUES(?,?,?,'{}',NULL)",(self.job,"a",data))
        db.commit()
        rows=trainer.collect(self.profile,self.root,set())
        self.assertEqual(rows[0]["truth"],{"back_truck":0})
        self.assertEqual(len(trainer.example(rows[0],self.root,True)),5)
        self.assertFalse(trainer.collect(self.profile,self.root,{frames[1]["source_sha256"]}))
        db.execute("UPDATE evidence_records SET confirmed='changed'")
        db.commit()
        with self.assertRaisesRegex(ValueError,"stale"):
            trainer.collect(self.profile,self.root,set())


class Native(Fixture):
    def test_sensor_channels_require_calibrated_returns(self):
        frames=clip_inputs()
        ranges=[dict(frame=1,label="car",box=[.2,.4,.3,.6],range_m=20,points=8,depth_iqr_m=1)]
        data=dict(state="raw_lidar_calibrated",camera_object_ranges=ranges,
                  timestamps=[.1*i for i in range(6)],ego_speed_mps=[5]*5,
                  ego_geometry={"frames":[0,1,2],"positions":[[0,0],[2,0],[2,3]]})
        x=feedback.sequence(frames,{"lidar_events":data})
        self.assertEqual(len(x[0]),113)
        self.assertAlmostEqual(x[2][-1],.5)
        data["state"]="raw_lidar_aligned"
        y=feedback.sequence(frames,{"lidar_events":data})
        self.assertNotEqual(x[1],y[1])
        self.assertEqual(x[2],y[2])
        model=models.create(dict(self.profile,sensors=True),"cpu")
        self.assertTrue(0<=model.forward(x)<=1)

    def test_box_loss_assignment_and_empty_frame(self):
        logits=torch.zeros(2,requires_grad=True)
        boxes=torch.tensor([[.2,.2,.2,.2],[.6,.6,.3,.3]],requires_grad=True)
        loss=models.query_loss(logits,boxes,[[.1,.1,.31,.31]])
        loss.backward()
        self.assertLess(logits.grad[0].item(),0)
        self.assertGreater(logits.grad[1].item(),0)
        self.assertGreater(boxes.grad.abs().sum().item(),0)
        self.assertTrue(torch.isfinite(models.query_loss(logits,boxes,[])))

    def test_order_and_checkpoint(self):
        torch.manual_seed(8)
        model=models.create(self.profile,"cpu")
        seq=torch.randn(6,79)
        initial=model.snapshot()
        value=model.forward(seq)
        self.assertNotEqual(value,model.forward(seq.flip(0)))
        opt=torch.optim.AdamW(model.parameters().values(),lr=.003)
        _,n=model.step(seq,1,opt)
        self.assertGreater(n,0)
        self.assertNotEqual(value,model.forward(seq))
        model.restore(initial)
        self.assertEqual(value,model.forward(seq))
        with self.assertRaises(ValueError):
            model.restore({})

    def test_release_and_leakage(self):
        train=record(0)
        with self.assertRaisesRegex(ValueError,"reserved"):
            trainer.validate([train],self.profile,{train["sha256"]})
        with self.assertRaisesRegex(ValueError,"sealed"):
            trainer.validate([record(2,"test")],self.profile,set())
        with self.assertRaisesRegex(ValueError,"overlap"):
            trainer.validate([train,dict(record(2,"dev"),group=train["group"])],self.profile,set())
        path=self.root/"split.json"
        trainer.freeze_splits([train],path)
        with self.assertRaisesRegex(ValueError,"historical"):
            trainer.freeze_splits([dict(train,split="dev")],path)
        with patch.dict(os.environ,PERCEPTION_CHANNEL="production"),self.assertRaises(ValueError):
            trainer.train(self.profile,[],self.root,self.root,self.identity)

    def test_increment_revoke_and_gate(self):
        rows=[record(i) for i in range(8)]+[record(i,"regression") for i in range(20,24)]
        def sample(row,root,temporal):
            return torch.ones(6,79)*(int(row["event"])%2)
        def run():
            return trainer.train(self.profile,rows,self.root,self.root,self.identity)
        with patch.dict(os.environ,{},clear=True),patch.object(trainer,"example",sample), patch.object(trainer,"fingerprint",return_value=self.identity):
            first=run()
            self.assertEqual(first,run())
            rows.append(record(8))
            second=run()
            self.assertEqual(second["update"],"incremental")
            self.assertEqual(second["added"],1)
            self.assertEqual(second["replayed"],8)
            self.assertFalse(second["eligible"])
            self.assertEqual(first["id"],second["parent"])
            rows.pop()
            third=run()
            self.assertEqual(third["update"],"rebuild")
            folder=self.root/third["scope"]/third["id"]
            with (folder/"delta.pt").open("ab") as stream:
                stream.write(b"changed")
            with self.assertRaisesRegex(ValueError,"artifact"):
                run()

    def test_unseen_eval(self):
        rows=[record(i) for i in range(8)]
        sample=lambda row,root,temporal:torch.ones(6,79)
        with patch.dict(os.environ,{},clear=True),patch.object(trainer,"example",sample), patch.object(trainer,"fingerprint",return_value=self.identity):
            r=trainer.train(self.profile,rows,self.root,self.root,self.identity)
        path=self.root/r["scope"]/r["id"]
        inputs=[record(i,"test") for i in range(10,14)]
        y={x["sha256"]:x.pop("truth") for x in inputs}
        for x in inputs:
            x.pop("baseline")
        policy=dict(unit="event",classes=["back_truck"],contract="test",
                    inputs_sha256=digest(inputs),baseline_sha256=digest(y),truth_sha256=digest(y))
        truth=self.root/"truth.json"
        trainer.atomic(truth,y)
        with patch.object(validation,"fingerprint",return_value=self.identity),patch.object(validation,"example",sample):
            output=validation.assess(path,self.root,inputs,y,truth,policy,self.root/"audit")
        self.assertFalse(output["eligible"])
        self.assertFalse(output["production_authorized"])
        self.assertIn("prior_regression_not_passed",output["blocked"])
        self.assertTrue(read_json(self.root/"audit"/"candidate.json")["sha256"])
