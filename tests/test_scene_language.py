from copy import deepcopy
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from test_scene_mining import example
import perception_engine as engine
import scene_mining as m
import scene_search as search
import model_feedback
import incremental_training
import clip_flow


class Plans(unittest.TestCase):
    def test_legacy_scenes(self):
        for name,phrase in m.scenarios.TITLES.items():
            plan=engine.plan_scene(phrase)
            self.assertEqual(plan["branches"][0]["preset"],name)
        self.assertEqual(engine.plan_scene("帮我找前方大货车的场景")["branches"][0]["preset"],"back_truck")
        self.assertEqual(engine.plan_scene("白色货车")["recommended"],"ground")
        self.assertEqual(engine.plan_scene("洒水车")["recommended"],"ground")
        self.assertEqual(len(engine.plan_scene("水马或者路桩")["branches"]),2)

    def test_join_direction_and_missing_track(self):
        c=example()
        c["tags"]=dict(time=["夜晚"],weather=["雨天"])
        other=deepcopy(c["tracks"][0])
        for d in other:
            d.update(label="motorcycle",raw_label="motorcycle",x_m=d["x_m"]+6)
        c["tracks"].append(other)
        plan=engine.plan_scene("帮我挖掘夜间雨天，前方有摩托车，摩托车后面跟着一辆大货车的场景")
        event,=engine.language_events(c,plan)
        self.assertEqual(event["routes"],["metric"])
        self.assertFalse(engine.language_events(c,engine.plan_scene("摩托车跟着大货车")))
        self.assertTrue(engine.language_events(c,engine.plan_scene("货车跟随摩托车持续2秒")))
        for d in other:
            d.pop("x_m")
            d["box"]=[.4,.2,.55,.5]
        self.assertEqual(engine.language_events(c,plan)[0]["routes"],["image_proxy"])
        other[2]["frame"]=9
        self.assertFalse(engine.language_events(c,engine.plan_scene("货车跟随摩托车连续5帧")))
        c["tags"].pop("time")
        flags=set()
        self.assertFalse(engine.language_events(c,plan,flags))
        self.assertIn("missing_time",flags)

    def test_filters(self):
        c=example()
        self.assertTrue(engine.language_events(c,engine.plan_scene("雪天持续2秒货车")))
        self.assertTrue(engine.language_events(c,engine.plan_scene("货车TTC小于3秒")))
        self.assertFalse(engine.language_events(c,engine.plan_scene("至少两辆货车")))
        self.assertFalse(engine.language_events(c,engine.plan_scene("货车排除行人连续7帧")))
        self.assertFalse(engine.language_events(c,engine.plan_scene("货车20米以内")))
        self.assertTrue(engine.language_events(c,engine.plan_scene("雪天")))
        self.assertEqual(engine.plan_scene("雪天大货车"),engine.plan_scene(" 雪天大货车 "))
        for invalid in ["白天夜间行人","货车排除货车","前方货车超过10秒","行人10米到5米",
                        "货车逆行","行人-3米内","雪天或","夜间摩托车或自行车","不要雪天"," "]:
            with self.subTest(query=invalid),self.assertRaises(ValueError):
                engine.plan_scene(invalid)


class Api(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name)
        self.db=self.root/"clips.db"
        frames=example()["frames"]
        for f in frames:
            f.update(objects=[],speed_bumps={},height=32,width=32)
        self.frames=frames
        with closing(sqlite3.connect(self.db)) as c,c:
            c.executescript("""
                CREATE TABLE clips(id TEXT,project TEXT,src_hash TEXT,video TEXT,active INTEGER);
                CREATE TABLE evidence_records(id TEXT,source_hash TEXT,evidence BLOB,context BLOB,policy TEXT,confirmed TEXT);
                CREATE TABLE detail(id TEXT,payload BLOB);""")
            for uid in ("a","b","c"):
                c.execute("INSERT INTO clips VALUES (?,?,?,?,1)",(uid,"p",uid,uid))
                c.execute("INSERT INTO evidence_records VALUES (?,?,?,?,?,?)",
                          (uid,uid,m._pack(dict(detection=dict(frames=frames))),None,"version",
                           json.dumps(dict(weather=["雪天"],static_obstacles=["路桩"]))))
                c.execute("INSERT INTO detail VALUES (?,?)",(uid,m._pack(dict(frame_paths=[f["path"] for f in frames]))))
        self.body=dict(project="p",query="路桩",size=1)

    def test_feedback_and_isolation(self):
        before=self.db.read_bytes()
        with patch.object(clip_flow,"ROOT",self.root):
            result=clip_flow.act(dict(self.body,action="mine_scene"))
        self.assertEqual(result["next"],"a")
        label=result["label"]
        self.assertFalse(result["items"][0]["training_eligible"])
        self.assertEqual(model_feedback.latest(self.root),[])
        cursor=dict(self.body,cursor="a",plan_id=result["plan_id"])
        self.assertEqual(engine.search_page(self.root,cursor)["next"],"b")
        with self.assertRaises(ValueError):
            engine.search_page(self.root,dict(cursor,query="雪天"))
        with patch.object(search,"reserved",return_value=({"a"},set(),set())):
            self.assertEqual(engine.search_page(self.root,self.body)["coverage"]["reserved"],1)
        body=dict(label=label,decision="yes",scene_query="路桩",revision=0,start=0,end=4)
        args=(self.root,"a",dict(src_hash="a",video="a"),result["items"][0]["evidence_revision"],self.frames)
        with self.assertRaises(ValueError):
            model_feedback.event(*args,dict(body,scene_query="货车"))
        rev=model_feedback.event(*args,body)
        profile=dict(family="temporal",label=label)
        self.assertEqual(len(incremental_training.collect(profile,self.root,set())),1)
        self.assertEqual(incremental_training.collect(profile,self.root,{"1"}),[])
        model_feedback.event(*args,dict(body,decision="withdraw",revision=rev))
        self.assertEqual(incremental_training.collect(profile,self.root,set()),[])
        self.assertEqual(before,self.db.read_bytes())

    def test_shared_fusion_only_writes_shadow(self):
        import perception_fusion as policy
        env={"PERCEPTION_FUSION_MODE":"shadow","SCENE_HUB_SHA256":"c"*64}
        frame=np.zeros((32,32,3),np.uint8)
        adapter=Mock(identity="production@test",fusion_hub=env["SCENE_HUB_SHA256"],fusion_fast_pin="")
        adapter.fusion_fast.return_value=[dict(label="truck",box=[5,5,26,25],score=.91)]
        with patch.dict("os.environ",env),patch.object(search.ce,"read_matching_frame",return_value=frame):
            req=dict(self.body,query="货车",mode="evidence",queued_mining=True,fusion_pin=policy.contract())
            before=self.db.read_bytes()
            page=engine.search_page(self.root,req,ground=adapter)
            self.assertFalse(page["items"])
            self.assertEqual(len(page["fusion_shadow"]),1)
            event=page["fusion_shadow"][0]
            self.assertFalse(event["training_eligible"])
            self.assertFalse(event["baseline_hit"])
            self.assertTrue(event["observations"])
            self.assertEqual(before,self.db.read_bytes())
            with self.assertRaises(ValueError):
                engine.search_page(self.root,dict(req,fusion_pin={"version":"wrong"}),ground=adapter)

    def test_traffic_sign_routes(self):
        svc=Mock(identity="production@fixture")
        svc.signs.return_value=[dict(label="traffic sign",tsr_class="guide",source="tsr_sign.pt",
                                     score=.92,box=[4,6,23,26])]
        request=dict(self.body,query="道路交通标识牌",mode="auto")
        with patch.object(search.ce,"read_matching_frame",return_value=np.zeros((32,32,3),np.uint8)):
            result=engine.search_page(self.root,request,ground=svc)
        self.assertTrue(result["items"])
        self.assertGreater(result["coverage"]["tsr_frames"],0)
        self.assertFalse(result["items"][0]["training_eligible"])
        svc.assert_not_called()
        with patch.dict("os.environ",SCENE_HUB_REGISTRY=""),self.assertRaises(RuntimeError):
            engine.search_page(self.root,request)
        for f in self.frames:
            f["signs"]=[dict(label="guide",score=.9,box=[.2,.2,.45,.5])]
        with closing(sqlite3.connect(self.db)) as c,c:
            c.execute("UPDATE evidence_records SET evidence=?",(m._pack(dict(detection=dict(frames=self.frames))),))
        self.assertTrue(engine.search_page(self.root,dict(request,mode="evidence"))["items"])
        for f in self.frames:
            f["signs"][0]["label"]="signal"
        with closing(sqlite3.connect(self.db)) as c,c:
            c.execute("UPDATE evidence_records SET evidence=?",(m._pack(dict(detection=dict(frames=self.frames))),))
        self.assertFalse(engine.search_page(self.root,dict(request,mode="evidence"))["items"])

    def test_open_and_review(self):
        im=np.zeros((32,32,3),np.uint8)
        def ground(im,labels):
            return [dict(label="forklift",box=[1,2,15,18],score=.7)]
        with patch.object(search.ce,"read_matching_frame",return_value=im):
            r=engine.search_page(self.root,dict(self.body,query="叉车",mode="auto"),ground=ground)
            self.assertEqual(len(r["items"]),1)
            self.assertEqual(r["items"][0]["end"]-r["items"][0]["start"],2)
            self.assertEqual(r["coverage"]["grounded_frames"],2)
            judge=Mock(identity="mock")
            judge.vote.side_effect=[[.8,.2,0],[.2,.8,0]]
            r=engine.search_page(self.root,dict(self.body,mode="vote"),judge=judge)
            self.assertEqual(r["items"][0]["vote"],"support")
            self.assertFalse(r["items"][0]["training_eligible"])
            self.assertEqual(judge.vote.call_count,2)
            judge.vote.side_effect=[[.1,.9,0],[.9,.1,0]]
            r=engine.search_page(self.root,dict(self.body,query="叉车",mode="vote"),judge=judge)
            self.assertFalse(r["items"])
            self.assertEqual(r["coverage"]["vote_reject"],1)
        self.assertFalse(engine.search_page(self.root,dict(self.body,query="叉车"))["items"])
        self.assertFalse(model_feedback.latest(self.root))
        with self.assertRaises(ValueError):
            engine.search_page(self.root,dict(self.body,source="other"))
        with patch.dict("os.environ",SCENE_HUB_REGISTRY=""),self.assertRaises(RuntimeError):
            engine.search_page(self.root,dict(self.body,mode="vote"))

    def test_opt_in_discovery(self):
        plan=dict(profiles=[],clips=self.root,scene_language=dict(threshold=.5,lr=.001,min_each=10,epochs=1))
        self.assertFalse(incremental_training.scene_profiles(plan))
        for query in ("摩托车后面跟着货车","叉车"):
            spec=engine.plan_scene(query)
            body=dict(scene_query=query,label=search.label_for(spec),start=0,end=4,decision="no",revision=0)
            model_feedback.event(self.root,"a",dict(src_hash="a",video="a"),"rev",self.frames,body)
        profiles=incremental_training.scene_profiles(plan)
        self.assertEqual(len(profiles),1)
        self.assertEqual(profiles[0]["label"],search.label_for(engine.plan_scene("摩托车后面跟着货车")))
        self.assertFalse(incremental_training.scene_profiles(dict(plan,scene_language=None)))

    def test_busy_auto_visible_and_explicit_vote_fails(self):
        import scene_adapter
        with patch.dict("os.environ",SCENE_HUB_REGISTRY="bound"),patch.object(
                scene_adapter,"bound_models",side_effect=scene_adapter.GpuBusy("busy")):
            page=engine.search_page(self.root,dict(self.body,query="前方货车",mode="auto"))
            self.assertEqual(page["plan"]["recommended"],"vote")
            self.assertEqual(page["mode"],"evidence")
            self.assertIn("busy",page["warnings"][-1])
            with self.assertRaises(scene_adapter.GpuBusy):
                engine.search_page(self.root,dict(self.body,mode="vote"))
