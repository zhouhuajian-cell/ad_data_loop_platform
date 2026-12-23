import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import perception_acceptance as gate
import perception_feedback as feedback
import perception_learning as learning
import perception_scenarios as scenes
import perception_validation as val


def sample(i,split="train"):
    key=hashlib.sha256(str(i).encode()).hexdigest()
    a=i%2
    b=i%4<2
    return dict(sha256=key,split=split,group=key,route=key,event=key,near_duplicate=key,
                truth={"cone":a},reviewer="reviewed",region="A" if b else "B",
                weather="雪天" if b else "晴天",time="白天" if b else "夜晚",
                vehicle="car" if b else "truck",distance="near" if b else "far")


def examples():
    rows=[sample(i) for i in range(8)]+[sample(i,"test") for i in range(8,48)]
    truth={r["sha256"]:dict(r["truth"]) for r in rows[8:]}
    policy=dict(classes=["cone"],unit="frame",ground_truth_review="manual",independence_review="checked",
                slices={k:sorted({r[k] for r in rows}) for k in val.AXES})
    return rows,truth,policy


class Evaluation(unittest.TestCase):
    def test_lower_slice_blocks_even_with_better_total(self):
        rows,y,p=examples()
        a,b=[{k:dict(v) for k,v in y.items()} for _ in range(2)]
        for i in (9,13):
            a[rows[i]["sha256"]]["cone"]=0
        b[rows[11]["sha256"]]["cone"]=0
        report=val.score(rows,a,b,p)
        by=report["by_label"]["cone"]
        self.assertGreater(by["all"]["candidate"]["r"],by["all"]["baseline"]["r"])
        self.assertIn("r_regression",by["time=夜晚"]["issues"])
        self.assertFalse(report["eligible"])

    def test_precision_and_empty(self):
        rows,y,p=examples()
        b={k:dict(v) for k,v in y.items()}
        b[rows[8]["sha256"]]["cone"]=1
        self.assertIn("p_regression",val.score(rows,y,b,p)["by_label"]["cone"]["all"]["issues"])
        empty={k:{"cone":0} for k in y}
        self.assertFalse(val.score(rows,y,empty,p)["eligible"])
        p["slices"]["region"].append("missing")
        self.assertFalse(val.score(rows,y,y,p)["eligible"])
        with self.assertRaises(ValueError):
            val.score(rows,{},y,p)

    def test_leakage(self):
        for field in ("group","event","route","sha256","video","near_duplicate"):
            rows,y,p=examples()
            rows[0][field]=rows[8][field]="shared"
            with self.assertRaisesRegex(ValueError, "overlap"):
                val.score(rows,y,y,p)

    def test_boxes(self):
        box=[0,0,1,1]
        self.assertEqual(val.box_counts([box],[box,box],.5),(1,1,0,0))
        self.assertEqual(val.box_counts([box],[],.5),(0,0,1,0))
        with self.assertRaises(ValueError):
            val.box_counts([box],[[0,0,1,float("nan")]],.5)

    def test_pinned_artifacts_and_production(self):
        rows,y,policy=examples()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            d=root/"objects"
            d.mkdir()
            plan=dict(baseline_build="base",protected=["frame/cone"],suites=[dict(
                name="objects",policy=policy,truth_sha256=val.digest(rows),
                contract="frame-v1",baseline_sha256=val.digest(y))])
            learning.atomic(root/"plan.json",plan)
            learning.atomic(d/"truth.json",rows)
            for role,build in (("baseline","base"),("candidate","new")):
                learning.atomic(d/(role+".json"),dict(build=build,predictions=y,
                    contract="frame-v1",sha256=val.digest(y)))
            result=gate.evaluate(plan,root,"base","new")
            self.assertTrue(result["eligible"])
            with patch.dict(os.environ,PERCEPTION_CHANNEL="production",
                    PERCEPTION_PLAN_SHA256=val.digest(plan),PERCEPTION_REPORT_SHA256=val.digest(result),
                    PERCEPTION_ACCEPTANCE_DIR=tmp,PERCEPTION_BASELINE_BUILD="base"):
                with self.assertRaisesRegex(ValueError,"scope"):
                    gate.production_check("new")
                with patch.object(gate,"required_scope",return_value={"frame/cone"}):
                    gate.production_check("new")
                    with self.assertRaises(ValueError):
                        gate.production_check("other")
            rows[8]["truth"]["cone"]=1
            learning.atomic(d/"truth.json",rows)
            with self.assertRaisesRegex(ValueError,"truth"):
                gate.evaluate(plan,root,"base","new")


class Feedback(unittest.TestCase):
    def test_review_hints_preserve_detection_and_membership(self):
        model=dict(heads={"cone":dict(state="shadow",weights=[1,-1],cut=0)},members={})
        features=np.eye(2)
        raw=[[],[{"label":"cone","score":.9}]]
        hits=learning.disagreements(model,features,raw,["cone"])
        self.assertEqual([h[0]["reason"] for h in hits],["possible_fn","possible_fp"])
        self.assertEqual(raw,[[],[{"label":"cone","score":.9}]])

    def test_current_only_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"job").mkdir()
            learning.atomic(root/"job"/"config.json",dict(mode="object"))
            row=dict(path="/video.mp4/.ad-ref-v1/id/1/a.jpg",sha256="a")
            feedback.record(root,"job",row,"cone","no",0)
            rows,hard=feedback.collect(root)
            self.assertEqual(rows[0]["truth"],{"cone":0})
            self.assertEqual(hard[0]["kind"],"negative")
            self.assertEqual(feedback.collect(root,{"a"}),([],[]))
            with self.assertRaises(ValueError):
                feedback.record(root,"job",row,"cone","yes",0)
            feedback.record(root,"job",row,"cone","",1)
            self.assertEqual(feedback.collect(root),([],[]))

    def test_incremental_equals_rebuild(self):
        rows=[sample(i) for i in range(8)]+[sample(i,"dev") for i in range(8,12)]
        called=[]
        def features(batch):
            called.extend(r["sha256"] for r in batch)
            return np.eye(2)[[r["truth"]["cone"] for r in batch]]
        old=learning.fit(rows,features)
        called.clear()
        more=rows+[sample(13)]
        new=learning.fit(more,features,old)
        self.assertNotIn(rows[0]["sha256"],called)
        self.assertEqual(new["heads"],learning.fit(more,features)["heads"])
        self.assertEqual(new["new_samples"],1)
        self.assertEqual(learning.fit(rows,features,new)["update"],"rebuild")
        more[0]["truth"]["cone"]=1
        self.assertEqual(learning.fit(more,features,new)["update"],"rebuild")

    def test_test_never_used_by_training_loop(self):
        rows=[sample(i) for i in range(8)]+[sample(i,"dev") for i in range(8,12)]
        rows.append(sample(20,"test"))
        def features(batch):
            self.assertTrue(all(r["split"]!="test" for r in batch))
            return np.eye(2)[[r["truth"]["cone"] for r in batch]]
        with tempfile.TemporaryDirectory() as tmp:
            a=learning.cycle(rows,features,Path(tmp),"v")
            self.assertEqual(a,learning.cycle(rows,features,Path(tmp),"v"))
            b=learning.cycle(rows+[sample(21)],features,Path(tmp),"v")
            self.assertEqual(b["parent"],a["id"])
            self.assertEqual(b["status"],"blocked")


class Context(unittest.TestCase):
    def test_composable_query(self):
        tracks=[[dict(frame=i,raw_label="person",box=[.35,.2,.5,.65]) for i in range(3)],
                [dict(frame=i,raw_label="person",box=[.6,.25,.7,.68]) for i in range(3)]]
        rule=dict(classes=["person"],count=2,frames=3,time="夜晚",weather="雨天",corridor=[.3,.8])
        tags=dict(time=["夜晚"],weather=["雨天"])
        self.assertTrue(scenes.query_tracks(tracks,{},tags,rule))
        self.assertFalse(scenes.query_tracks(tracks,{},tags,dict(rule,min_m=30)))
        self.assertFalse(scenes.query_tracks(tracks,{},tags,dict(rule,weather="雪天")))
        self.assertFalse(scenes.query_tracks(tracks,{},tags,dict(rule,frames=4)))
        with self.assertRaises(ValueError):
            scenes.query_tracks(tracks,{},tags,dict(rule,unsupported=True))

    def test_calibrated_night(self):
        tracks=[]; sensors=[]
        for label,depth in (("motorcycle",40),("truck",52)):
            track=[]
            for i in range(6):
                item=dict(frame=i,label=label,box=[.42,.2,.58,.6])
                track.append(item)
                sensors.append(dict(item,range_m=depth,points=10,depth_iqr_m=1))
            tracks.append(track)
        lidar=dict(state="raw_lidar_calibrated",camera_object_ranges=sensors)
        def codes():
            return {v["code"] for v in scenes.contextual(tracks,dict(lidar_events=lidar),"夜晚")}
        self.assertEqual(codes(),{"motorcycle_depth","following_truck"})
        lidar["state"]="raw_lidar_aligned"
        self.assertFalse(codes())

    def test_snow_and_bends(self):
        track=[dict(frame=i,raw_label="bicycle",rider_support=True,box=[0,0,1,1]) for i in range(3)]
        context=dict(lidar_events=dict(ego_geometry=dict(frames=list(range(6)),distance_m=30,
            heading_change_deg=55,max_lateral_residual_m=4)))
        labels=dict(weather=["雪天"],scene=["城市道路"])
        hits=scenes.contextual([track],context,labels=labels)
        self.assertEqual({h["code"] for h in hits},{"snow_rider","urban_turn"})
        self.assertTrue(all(h["status"]=="review" for h in hits))
        self.assertFalse(scenes.contextual([track],context))
