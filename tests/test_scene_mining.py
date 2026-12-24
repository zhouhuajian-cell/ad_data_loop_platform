import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import ExitStack
from unittest.mock import Mock,patch
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import perception_engine as engine
import scene_mining as mining
import scene_review as review
from scene_query import current
from scene_batch import write_review
from perception_validation import digest
import perception_specialists as ops


def example():
    frames=[dict(index=i,source_sha256=str(i),readable=True,path=str(i)) for i in range(10)]
    track=[dict(frame=i,score=.8,raw_label="truck",label="truck",box=[.35,.25,.65,.7]) for i in range(2,8)]
    positions={(d["frame"],"truck",tuple(d["box"])):[20-d["frame"]*2,.3] for d in track}
    times=[i*.5 for i in range(10)]
    mining._motion(track,times,{},positions)
    return dict(uid="id",group="video",source_hash="sha",frames=frames,revision="a",times=times,
                tracks=[track],tags={"weather":["雪天"]},context={},presets=[])


class Scenes(unittest.TestCase):
    def test_physical(self):
        rec=example()
        rule=dict(classes=["truck"],ttc_s=3,ego_half_width_m=1.5,frames=3,weather="雪天",pre_s=1,post_s=1)
        hit,=engine.mine_events(rec,rule)
        self.assertEqual(hit["trigger"],[5,7])
        self.assertEqual((hit["start"],hit["end"]),(3,9))
        self.assertTrue(hit["complete"])
        self.assertFalse(hit["training_eligible"])
        self.assertFalse(engine.mine_events(rec,dict(rule,weather="雨天")))
        self.assertFalse(engine.mine_events(rec,dict(rule,lane_id="ego")))
        self.assertFalse(engine.mine_events(rec,dict(rule,lateral_speed_mps=.2)))
        for d in rec["tracks"][0]:
            d.pop("x_m")
        self.assertFalse(engine.mine_events(rec,rule))
        with self.assertRaises(ValueError):
            engine.mine_events(rec,dict(rule,bad=10))

    def test_metric_quality_and_gaps(self):
        item=dict(frame=1,label="truck",range_m=20,box=[0,0,1,1],points=6,depth_iqr_m=1,body_xy_m=[20,1])
        context=dict(lidar_events=dict(state="raw_lidar_calibrated",camera_object_ranges=[item]))
        self.assertEqual(len(mining._positions(context)[1]),1)
        item["points"]=2
        self.assertFalse(mining._positions(context)[1])
        rec=example()
        rec["times"]=None
        del rec["tracks"][0][2]
        self.assertFalse(engine.mine_events(rec,dict(classes=["truck"],frames=4)))
        hit,=engine.mine_events(rec,dict(classes=["truck"]))
        self.assertFalse(hit["complete"])
        self.assertFalse(engine.mine_events(rec,dict(classes=["truck"],min_seconds=1)))

    def test_selection(self):
        event,=engine.mine_events(example(),dict(classes=["truck"]))
        other=dict(event,uid="other",frame_hashes=["x"],key_sha="x")
        self.assertEqual(len(engine.select_events([event,event,other],3)),2)
        self.assertEqual(len(engine.select_events([event,other],3,{event["key_sha"]:[1,0],"x":[1,0]})),1)
        self.assertFalse(engine.select_events([event],3,quotas={"hard":0}))

    def test_no_model_load_for_invalid_request(self):
        model=Mock()
        views=[np.zeros((60,90,3),dtype=np.uint8)]*3
        for args,batch in [({"description":"truck"},views[:2]),({"path":"x"},views),
                           ({"description":"x"},views*2),({},views)]:
            with self.assertRaises(ValueError):
                ops.run(model,"scene_vote",args,batch)
        model.load.assert_not_called()

    def test_report_roundtrip(self):
        event,=engine.mine_events(example(),dict(classes=["truck"]))
        event.update(code="back_truck")
        event["form"]=engine.feedback_request(event)
        rows=json.loads(json.dumps([event]))
        record=dict(events=rows,events_sha256=digest(rows))
        with tempfile.TemporaryDirectory() as d:
            html=Path(d)/"review.html"
            write_review(dict(truck_front=record),html,"https://example.com")
            text=html.read_text(encoding="utf8")
            self.assertIn("event=back_truck",text)
            self.assertNotIn("decision=",text)
            rows[0]["uid"]="modified"
            with self.assertRaises(ValueError):
                write_review(dict(truck_front=record),html,"https://example.com")

    def test_motion_does_not_cross_missing_frame(self):
        track=[dict(frame=i,label="car",box=[0,0,1,1]) for i in (0,2)]
        positions={(d["frame"],"car",tuple(d["box"])):[20,1] for d in track}
        mining._motion(track,[0,.1,.2],{},positions)
        self.assertNotIn("relative_vx",track[-1])

    def test_judge_and_feedback(self):
        rec=example()
        event,=engine.mine_events(rec,dict(classes=["truck"]))
        idx=Mock()
        idx.get.return_value=rec
        judge=Mock(identity="stub")
        judge.vote.return_value=[.31,.39,.30]
        with patch.object(review,"marked_frame",return_value=None):
            result=engine.review_event(idx,event,judge,"truck")
            self.assertEqual(result["vote"],"unclear")
            self.assertFalse(result["training_eligible"])
            self.assertNotIn("decision",engine.feedback_request(dict(result,code="back_truck")))
            judge.vote.return_value=[1,2,3]
            with self.assertRaises(ValueError):
                engine.review_event(idx,event,judge,"truck")
            with self.assertRaises(ValueError):
                engine.review_event(idx,dict(event,evidence_revision="old"),judge,"truck")
        queue=engine.review_queue([dict(event,vote=x) for x in ["support","reject","unclear"]],2)
        self.assertEqual([r["vote"] for r in queue],["reject","unclear"])

    def test_index_reuse_and_retirement(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            src=Path(tmp)/"clips.db"
            c=sqlite3.connect(src)
            stack.callback(c.close)
            c.executescript("""CREATE TABLE clips(id,project,src_hash,video,active);
              CREATE TABLE detail(id,payload);
              CREATE TABLE evidence_records(id,source_hash,policy,evidence,context,confirmed);
              INSERT INTO clips VALUES('id','test','hash','video',1);""")
            frames=example()["frames"]
            for f in frames:
                f["objects"]=[dict(label="truck",score=.9,box=[.3,.3,.7,.7])]
            c.execute("insert into detail values('id',?)",(mining._pack(dict(frame_paths=[f["path"] for f in frames])),))
            c.execute("insert into evidence_records values('id','hash','policy',?,NULL,'{}')",
                      (mining._pack(dict(detection=dict(frames=frames))),))
            c.commit()
            idx=engine.SceneIndex(Path(tmp)/"index.sqlite")
            stack.callback(idx.close)
            self.assertEqual(idx.sync(src,"test")["indexed"],1)
            self.assertEqual(idx.sync(src,"test")["reused"],1)
            result=list(idx.search(dict(code="back_truck")))
            self.assertTrue(current(src,result))
            self.assertEqual(idx.embed("m",lambda fs:[[1,0] for _ in fs]),10)
            self.assertEqual(idx.embed("m",None),0)
            self.assertTrue(list(idx.visual_search("m",[[1.,0.]],"example")))
            c.execute("update clips set active=0")
            c.commit()
            with self.assertRaises(ValueError):
                current(src,result)
            self.assertEqual(idx.sync(src,"test")["removed"],1)
            self.assertFalse(idx.similar("m",[[1,0]]))

