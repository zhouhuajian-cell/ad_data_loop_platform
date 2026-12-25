from pathlib import Path
import hashlib
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import road_feedback as rf
from road_acceptance import paired
from train_road_feedback import train


def fixture():
    return dict(version=rf.VERSION,features=rf.FEATURES,
                heads={label:dict(weights=[0]*1152,cut=1) for label in rf.LABELS})


class RoadReview(unittest.TestCase):
    def test_negative_head_is_scoped(self):
        rows=[dict(label=rf.BUMP,scale=s) for s in ("local-rubber","wide","road-context")]
        rows.append(dict(label=rf.BUMP,scale="local-rubber",reused_from="a"))
        rows.append(dict(label=rf.CONE,scale="wide"))
        model={"region":dict(weights=[1.,0.],bias=0.,threshold=0.)}
        rf.apply_regions(model,rows,[[-1.,0.],[.1,0.]])
        self.assertEqual([r["scale"] for r in rows],["wide","road-context","local-rubber","wide"])
        self.assertEqual(rows[0]["road_feedback"],rf.VERSION)

    def test_signature_and_version(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"head.json"
            path.write_text(json.dumps(fixture()))
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(rf.load(path,digest)["version"],rf.VERSION)
            with self.assertRaises(ValueError):rf.load(path,"0"*64)
            with patch.dict(os.environ,UE5_ROAD_FEEDBACK=str(path),PERCEPTION_CHANNEL="production"):
                with self.assertRaises(ValueError):rf.configured()

    def test_dense_row_and_cone_confusion(self):
        posts=[(rf.POST,[x,10,x+12,60],.5) for x in range(0,180,30)]
        scores=[[.11,.12,.02,.1] for _ in posts]
        out=rf.verify_extra(posts,scores,rf.LABELS,3,fixture(),np.zeros(1152))
        self.assertEqual(len(out),6)
        self.assertFalse(rf.verify_extra(posts[:1],scores[:1],rf.LABELS,3,fixture(),np.zeros(1152)))
        self.assertTrue(rf.verify_extra(posts[:1],[[.11,.1,.08,.2]],rf.LABELS,3,fixture(),np.zeros(1152)))
        self.assertTrue(rf.overlaps([1,2,14,58],[0,1,15,58]))
        self.assertFalse(rf.overlaps([1,2,14,58],[15,2,24,58]))

    def test_motion_and_recording_reset(self):
        track=rf.RepeatedRegion()
        box=[0,0,20,10]
        def observe(video,i,color=10):
            return track.repeated(f"{video}/.ad-ref-v1/v1/{i}/img.jpg",Image.new("L",(24,12),color),box)
        self.assertEqual([observe("a",i) for i in [10,20,35]],[False,False,True])
        self.assertFalse(observe("a",40,100))
        self.assertFalse(observe("b",45,100))
        self.assertFalse(observe("b",400,100))
        hit=dict(scale="local-rubber",road_gaps=[.01,-.01],bump_margin=.1)
        self.assertFalse(rf.retain_bump(hit,True,False))
        self.assertTrue(rf.retain_bump(hit,True,True))
        self.assertTrue(rf.retain_bump(dict(hit,reused_from="old"),True,False))
        self.assertTrue(rf.retain_bump(dict(hit,scale="wide"),True,False))

    def test_no_truth_inference_or_leakage(self):
        truth=dict.fromkeys(rf.LABELS,1)
        rows=[dict(sha256="a",group="1",split="train",truth=truth),
              dict(sha256="b",group="2",split="test",truth=truth,origin="human")]
        pred={"b":{l:[[.1,.1,.4,.4]] for l in rf.LABELS}}
        policy=dict(classes=list(rf.LABELS))
        report=paired(rows,pred,pred,policy)
        self.assertFalse(report["eligible"])
        self.assertIn("missing_dense_boxes",report["blocked"])
        self.assertIn("candidate_biased_sample",report["blocked"])
        for r in rows:r.update(boxes=pred["b"],boxes_complete=True)
        miss={"b":{l:[[.6,.6,.9,.9]] for l in rf.LABELS}}
        report=paired(rows,pred,miss,policy)
        self.assertEqual(report["box"]["by_label"][rf.POST]["all"]["candidate"]["tp"],0)
        self.assertEqual(report["frame"]["by_label"][rf.POST]["all"]["candidate"]["tp"],1)
        rows[1]["group"]="1"
        with self.assertRaises(ValueError):paired(rows,pred,pred,policy)

    def test_incremental_training_and_unseen_labels(self):
        reference=[dict(sha256=str(i),group=str(i),split="train" if i<8 else "dev",
                        truth=dict.fromkeys(rf.LABELS,i%2)) for i in range(12)]
        extra=[dict(sha256="12",group="12",truth={rf.POST:1},split="train"),
               dict(sha256="13",group="13",truth={rf.BUMP:0},split="holdout")]
        x=np.random.default_rng(4).normal(size=(14,1152))
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/"test"
            report=train(reference,extra,lambda batch:x[[int(r["sha256"]) for r in batch]],out)
            model=rf.load(out/"road.json",report["model_sha256"])
            self.assertEqual(model["heads"][rf.POST]["count"],[4,4])
            self.assertIn(rf.POST,model["frozen"])
            self.assertEqual(model["heads"][rf.BUMP]["count"],[4,4])
            self.assertFalse(report["eligible"])
            self.assertEqual(report["training_increment"],1)
