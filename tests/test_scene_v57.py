from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from test_scene_mining import example
import scene_mining as m
import scene_search as search
import scene_quality as quality
import scene_language as lang
import scene_jobs as jobs
import model_feedback
import scene_adapter


class ColdModel:
    identity="test-adapter"
    def objects(self,batch):
        return [[dict(label="person",box=[.32,.3,.47,.66],score=.88)] for _ in batch]

    def contrast(self,batch,phrases):
        return [[.8]+[.2]*(len(phrases)-1) for _ in batch]

    def __call__(self,im,labels):
        return [dict(label=next(iter(labels)),score=.88,box=[10,10,31,42])]


class ColdStart(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.uid="a"*64
        self.paths=[str(self.root/(str(i)+".png")) for i in range(7)]
        for i,p in enumerate(self.paths):
            Image.new("RGB",(64,64),(20+i,40,70)).save(p)
        self.source=self.root/"clips.db"
        with closing(sqlite3.connect(self.source)) as c,c:
            c.executescript("""
                CREATE TABLE clips(id TEXT,project TEXT,src_hash TEXT,video TEXT,active INTEGER);
                CREATE TABLE evidence_records(id TEXT,source_hash TEXT,evidence BLOB,context BLOB,policy TEXT,confirmed TEXT);
                CREATE TABLE detail(id TEXT,payload BLOB);""")
            c.execute("INSERT INTO clips VALUES (?,?,?,?,1)",(self.uid,"p","source","road"))
            c.execute("INSERT INTO detail VALUES (?,?)",(self.uid,m._pack(dict(frame_paths=self.paths))))
        self.body=dict(query="夜间雨天行人",mode="auto",project="p")

    def test_from_empty_database_to_review(self):
        before=self.source.read_bytes()
        page=search.search_page(self.root,self.body,ground=ColdModel())
        self.assertEqual(page["mode"],"hybrid")
        self.assertEqual(page["coverage"]["detected_frames"],7)
        hit,=page["items"]
        self.assertFalse(hit["focus"]["tagged"])
        self.assertTrue(hit["focus"]["stable"])
        self.assertEqual(hit["focus"]["inferred"],{"time":["夜晚"],"weather":["雨天"]})
        self.assertEqual(hit["focus"]["grade"],"priority")
        self.assertFalse(hit["training_eligible"])
        with jobs.transaction(self.root) as db:
            job=jobs.create(db,self.root,self.body)
            jobs.save_batch(db,jobs.lookup(db,job),page,0,False)
        vote=dict(job_action="raw_vote",job=job,ids=[self.uid],label=page["label"],decision="yes",
                  start=0,end=5,evidence_revision=hit["evidence_revision"],revision=0)
        result=jobs.handle(self.root,vote)
        self.assertTrue(result["ok"])
        self.assertFalse(model_feedback.latest(self.root,kind="event"))
        self.assertEqual(len(model_feedback.latest(self.root,kind="raw_event")),1)
        self.assertEqual(before,self.source.read_bytes())
        Image.new("RGB",(64,64)).save(self.paths[2])
        with self.assertRaises(ValueError):
            jobs.handle(self.root,dict(vote,revision=result["revision"]))

    def test_unknown_noun_and_missing_calibration(self):
        page=search.search_page(self.root,dict(self.body,query="洒水车"),ground=ColdModel())
        self.assertEqual(page["items"][0]["focus"]["targets"],["洒水车"])
        self.assertEqual(page["items"][0]["focus"]["grade"],"standard")
        metric=search.search_page(self.root,dict(self.body,query="行人20米以内"),ground=ColdModel())
        self.assertFalse(metric["items"])
        self.assertEqual(metric["coverage"]["missing_metric"],1)

    def test_specialist_cold_start(self):
        class Bump(ColdModel):
            def attach_bumps(self,frames):
                for f in frames:
                    f["speed_bumps"]=dict(candidates=[dict(box_norm=[.25,.6,.85,.75],similarity=.91)])
            def __call__(self,*args):
                raise AssertionError("unexpected generic detector")
        result=search.search_page(self.root,dict(self.body,query="减速带"),ground=Bump())
        self.assertEqual(result["coverage"]["specialist_frames"],7)
        self.assertEqual(result["items"][0]["code"],"speed_bump")

    def test_missing_tag_fields_are_not_a_negative(self):
        with closing(sqlite3.connect(self.source)) as c,c:
            frames=[dict(path=p,index=i,source_sha256=str(i),objects=[],readable=True)
                    for i,p in enumerate(self.paths)]
            c.execute("insert into evidence_records values(?,?,?,?,?,?)",
                      (self.uid,"source",m._pack(dict(detection=dict(frames=frames))),None,
                       "test",json.dumps(dict(objects=[],time=[],weather=[]))))
        result=search.search_page(self.root,dict(self.body,query="行人"),ground=ColdModel())
        self.assertEqual(result["coverage"]["detected_frames"],7)
        self.assertTrue(result["items"][0]["raw_ref"])

    def test_busy_does_not_scan_empty_evidence(self):
        with patch.dict("os.environ",SCENE_HUB_REGISTRY="pinned"),patch.object(
                scene_adapter,"bound_models",side_effect=scene_adapter.GpuBusy("busy")):
            with self.assertRaises(scene_adapter.GpuBusy):
                search.search_page(self.root,self.body)

    def test_reserved_image_never_reaches_model(self):
        sha=search.ce.Detector.read_versioned(self.paths[1])[2]
        with patch.object(search,"reserved",return_value=(set(),set(),{sha})),patch.object(
                ColdModel,"objects",side_effect=AssertionError):
            r=search.search_page(self.root,self.body,ground=ColdModel())
        self.assertEqual(r["coverage"]["reserved"],1)
        self.assertFalse(r["items"])


class Ranking(unittest.TestCase):
    def test_no_label_different_target_types_and_negative_vote(self):
        for word,label in [("自行车","bicycle"),("火车","train"),("摩托车","motorcycle"),
                           ("叉车","forklift"),("路桩","bollard"),("减速带","speed_bump")]:
            clip=example()
            for i,d in enumerate(clip["tracks"][0]):
                d.update(raw_label=label,label=label,score=.95 if i==2 else .72)
            plan=lang.plan_scene(word)
            events=lang.language_events(clip,plan)
            best=quality.choose(clip,events,plan)
            self.assertEqual(best["focus"]["frame"],4)
            self.assertEqual(best["focus"]["grade"],"priority")
            self.assertFalse(best["focus"]["tagged"])
            self.assertFalse(quality.apply_vote(dict(best,vote="reject"))["focus"]["priority"])

    def test_same_track_and_distinct_frames(self):
        clip=example()
        plan=lang.plan_scene("货车")
        events=lang.language_events(clip,plan)
        for f in clip["frames"]:
            f["source_sha256"]="repeat"
        info=quality.choose(clip,events,plan,{"objects":["大车"]})["focus"]
        self.assertFalse(info["stable"])
        self.assertTrue(info["weak_tag"])
        self.assertFalse(info["tagged"])

    def test_only_joint_visible_frames(self):
        clip=example()
        clip["tracks"].append([dict(d,raw_label="person",label="person") for d in clip["tracks"][0][1:5]])
        plan=lang.plan_scene("行人与货车")
        best=quality.choose(clip,lang.language_events(clip,plan),plan)
        self.assertEqual(len(best["focus"]["boxes"]),2)
        self.assertEqual(best["focus"]["span"],[3,6])
        self.assertIn(best["focus"]["frame"],range(3,7))

    def test_unlocalized_tag_never_claims_trajectory(self):
        clip=example()
        clip["tags"]["static_obstacles"]=["路桩"]
        plan=lang.plan_scene("路桩")
        best=quality.choose(clip,lang.language_events(clip,plan),plan)
        self.assertEqual(best["focus"]["grade"],"uncertain")
        self.assertTrue(best["focus"]["tagged"])
        self.assertNotIn("box",best["focus"])

    def test_manual_feedback_is_version_and_interval_bound(self):
        clip=example()
        plan=lang.plan_scene("货车")
        best=quality.choose(clip,lang.language_events(clip,plan),plan)
        label=search.label_for(plan)
        r=dict(label=label,item=clip["source_hash"],revision=7,
               payload=dict(evidence_revision="different",uid=clip["uid"],start=0,end=9,answer=0))
        quality.apply_feedback(best,[r],label)
        self.assertNotIn("human",best["focus"])
        r["payload"]["evidence_revision"]=clip["revision"]
        quality.apply_feedback(best,[r],label)
        self.assertFalse(best["focus"]["human"])
        self.assertEqual(best["focus"]["grade"],"uncertain")
