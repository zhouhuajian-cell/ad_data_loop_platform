import copy
import json
import os
from collections import Counter
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import clip_evidence
import fusion_clients as clients
import perception_engine as engine
import perception_frame_cache as cache
import perception_fusion as policy
import scene_adapter
import scene_language


def hit(label="traffic cone",score=.82):
    return dict(label=label,score=score,box=[30,30,70,85])


def clip(n=4):
    frames=[dict(index=i,source_sha256=str(i),readable=True,path=str(i)) for i in range(n)]
    return dict(uid="id",group="video",source_hash="sha",frames=frames,revision="1",
                times=[i*.1 for i in range(n)],tracks=[],tags={},context={},presets=[])


class Vision:
    cls=0
    names=["锥桶"]
    def __init__(self,score):
        self.score=score
        self.reference=np.array([1.])

    def features(self,images):
        class Array(np.ndarray):
            def cpu(self):
                return self
        return np.full((len(images),1),self.score).view(Array)


class FusionTests(unittest.TestCase):
    def setUp(self):
        pixels=np.random.default_rng(23).integers(0,255,(120,180,3),dtype=np.uint8)
        self.im=Image.fromarray(pixels)
        self.bgr=pixels[:,:,::-1].copy()
        self.cfg=dict(mode="object",labels=["锥桶"],confidence=.4)
        self.ref=dict(mode="image",reference_label="锥桶",similarity=.82,confidence=.4)
        self.meta=dict(path="frame.jpg")
        self.scope=dict(PERCEPTION_FUSION_MODE="shadow",SCENE_HUB_SHA256="a"*64)

    def test_cross_client_hub_cache(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        temp=tmp.name
        with patch.dict(os.environ,self.scope):
            scope=dict(models={"g":"sha",engine.core.WORLD_SMALL:"small"},ground="g")
            store=cache.FrameCache(Path(temp)/"frame.db",scope)
            self.addCleanup(store.close)
            calls=[]
            class Backend:
                def run(self,op,p,a):
                    calls.append((op,p))
                    if op=="detect":return dict(names=p["prompts"]),[np.zeros((0,6),dtype=np.float32)]
                    return dict(hits=[hit()]),[]
            def rpc(op,arr=(),**params):
                if op=="health":
                    return dict(hub=dict(policy="production",config="a"*64,frame_results={"enabled":True})),[]
                return store.run(Backend(),op,params,arr)
            adapter=scene_adapter.Adapter.__new__(scene_adapter.Adapter)
            adapter.fusion_hub="a"*64
            adapter.fusion_fast=lambda im,labels:policy.fast_operator(im,labels,engine.rpc,engine.core.WORLD_SMALL)
            adapter.call=lambda op,arr,**p:rpc(op,[np.asarray(im) for im in arr],**p)[0]
            with patch.object(engine.rpc,"call",side_effect=rpc),patch.object(engine.core,"service_endpoint",return_value=True):
                pin=policy.contract()
                frame=engine.shared_fusion(pin)
                out=clients.frame_review(frame,self.cfg,None,self.im,self.meta,[])
                self.assertEqual(out[0]["label"],"锥桶")
                self.assertFalse(out[0]["training_eligible"])
                self.assertFalse(clients.frame_review(frame,self.ref,Vision(.61),self.im,self.meta,[]))
                self.assertTrue(clients.frame_review(frame,self.ref,Vision(.92),self.im,self.meta,[]))
                state=clip()
                before=copy.deepcopy(state)
                with patch.object(clip_evidence,"read_matching_frame",return_value=self.bgr):
                    event=clients.clip_review(state,scene_language.plan_scene("锥桶"),
                                             engine.shared_fusion(pin,adapter),Counter())
                self.assertTrue(event["review_only"])
                self.assertFalse(event["training_eligible"])
                self.assertEqual(before,state)
                self.assertEqual(len(calls),2)
                self.assertGreaterEqual(store.stats["detect_hits"],3)
                self.assertGreaterEqual(store.stats["ground_hits"],3)
                self.assertEqual(calls[1][1]["labels"],policy.ROAD)
                scope["models"]["g"]="new-weights"
                clients.frame_review(frame,self.cfg,None,self.im,self.meta,[])
                self.assertEqual(len(calls),3)

    def test_cache_changes_with_backend_and_preserves_open_vocabulary(self):
        scope=dict(models={"obj":"a","small":"b"},trt=True,trt_weight="obj")
        def key(name,bundle):
            return cache.inputs("detect",dict(weight=name,prompts=["cone"],options={},fusion_bundle=bundle),
                                [self.bgr],scope)
        self.assertIsNone(key("obj","a"))
        self.assertNotEqual(key("small","a"),key("small","b"))

    def test_version_and_client_guards(self):
        with patch.dict(os.environ,self.scope):
            pin=policy.contract()
            with self.assertRaises(ValueError):
                engine.shared_fusion(dict(pin,version="old"))
            with self.assertRaises(RuntimeError):
                engine.shared_fusion(pin,SimpleNamespace(fusion_hub="other"))
            with patch.object(engine.core,"service_endpoint",return_value=False),self.assertRaises(RuntimeError):
                engine.shared_fusion(pin)
        with patch.dict(os.environ,{"PERCEPTION_FUSION_MODE":"off"}):
            self.assertIsNone(engine.shared_fusion(None))
            with self.assertRaises(ValueError):
                engine.shared_fusion(pin)

    def test_multiple_classes_and_protected_routes(self):
        calls=[]
        def detect(im,labels):
            calls.append(labels)
            return [hit("bollard"),hit()]
        fusion=policy.Fusion(detect)
        old=[hit("锥桶")]
        extra=clients.frame_review(fusion,dict(self.cfg,labels=["锥桶","路桩","减速带"]),None,self.im,self.meta,old)
        self.assertEqual([d["label"] for d in extra],["路桩"])
        self.assertEqual(old,[hit("锥桶")])
        for cfg in (dict(self.cfg,tsr_route={"pin":"1"}),dict(self.cfg,labels=["减速带"]),dict(self.cfg,paint_trial=True)):
            self.assertFalse(clients.frame_review(fusion,cfg,None,self.im,self.meta,[]))
        self.assertEqual(len(calls),1)

    def test_unseen_object_and_reference(self):
        fusion=policy.Fusion(lambda im,labels:[hit(next(iter(labels)))])
        matcher=SimpleNamespace(condition=SimpleNamespace(subject="forklift"))
        out=clients.frame_review(fusion,dict(self.cfg,target="叉车",condition="雪天"),matcher,self.im,self.meta,[])
        self.assertEqual(out[0]["object_key"],"forklift")
        self.assertTrue(out[0]["requires_condition_review"])
        matcher=Vision(.91)
        matcher.cls=None
        self.assertTrue(clients.frame_review(fusion,self.ref,matcher,self.im,self.meta,[]))

    def test_query_constraints_and_no_invented_temporal_event(self):
        state=clip(2)
        plan=scene_language.plan_scene("货车")
        fusion=policy.Fusion(lambda *_:[hit("truck")])
        with patch.object(clip_evidence,"read_matching_frame",return_value=self.bgr):
            self.assertIsNone(clients.clip_review(state,plan,fusion,Counter()))
            self.assertIsNone(clients.clip_review(clip(),scene_language.plan_scene("雪天货车"),fusion,Counter()))
            self.assertIsNotNone(clients.clip_review(clip(),plan,fusion,Counter()))
        self.assertEqual(state["tracks"],[])

    def test_temporal_requires_fresh_matching_evidence(self):
        f=policy.Fusion(lambda *_:[])
        for t in (0,.1,.2,.3,.4,.5):
            f.review(self.im,["truck"],[hit("truck")],seconds=t,source="one")
        self.assertEqual(f.counts["temporal_reuse"],4)
        for source,t,rows in [("two",.6,[hit("truck")]),("two",.7,[]),("two",.8,[])]:
            self.assertEqual(f.review(self.im,["truck"],rows,source=source,seconds=t),[])
        self.assertEqual(f.counts["ground_calls"],5)

    def test_small_strong_and_weak(self):
        f=policy.Fusion(lambda *_:[hit(score=.46)],lambda *_:[hit()])
        self.assertTrue(f.review(self.im,["traffic cone"],[]))
        self.assertEqual(f.counts["ground_calls"],0)
        f.fast_detector=lambda *_:[hit(score=.44)]
        self.assertTrue(f.review(self.im,["traffic cone"],[])[0]["corroborated"])
        self.assertEqual(f.counts["ground_calls"],1)

    def test_bad_response_not_downgraded(self):
        with self.assertRaises(ValueError):
            policy.Fusion(lambda *_:[hit("other")]).review(self.im,["truck"],[])
        with self.assertRaises(ValueError):
            policy.Fusion(lambda *_:[hit("truck",float("nan"))]).review(self.im,["truck"],[])

    def test_student_scope_and_drift(self):
        import perception_fastpath as fast
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)
            pt=src/"model.pt"
            pt.write_bytes(b"fixed test")
            key=fast.digest(pt)
            row=dict(prompts=["bicycle"],file=pt.name,sha256=key,student=key,teacher="1"*64,
                     training_split="2"*64,scope="generic",backend="distilled",input=[1,3,640,640])
            f=src/"profile.json"
            def register():
                f.write_text(json.dumps(dict(version=fast.VERSION,mode="shadow",routes=[row])))
                os.environ["PERCEPTION_FUSION_FAST_SHA256"]=fast.digest(f)
                return fast.pin()
            with patch.dict(os.environ,{"PERCEPTION_FUSION_FAST_MANIFEST":str(f)}):
                pin=register()
                self.assertTrue(fast.resolve(pin,["bicycle"]))
                self.assertIsNone(fast.resolve(pin,["truck"]))
                pt.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    fast.resolve(pin,["bicycle"])
                row.update(scope="tsr")
                with self.assertRaises(ValueError):
                    fast.resolve(register(),["bicycle"])

    def test_image_and_object_results_do_not_mix(self):
        from contextlib import closing
        import sqlite3
        f=policy.Fusion(lambda *_:[hit()])
        with tempfile.TemporaryDirectory() as tmp,patch("tsr_rc3_local.local_root",side_effect=lambda p:p):
            for spec in (self.ref,self.cfg):
                cfg=dict(spec,shared_fusion={"version":policy.VERSION})
                folder=Path(tmp)/spec["mode"]
                folder.mkdir()
                clients.frame_batch(f,cfg,Vision(.9),[(self.im,self.meta)],[[]],folder,{})
                with closing(sqlite3.connect(folder/"fusion-review.sqlite3")) as db:
                    stored=json.loads(db.execute("select payload from candidates").fetchone()[0])
                self.assertEqual(stored["mode"],spec["mode"])
                self.assertTrue(stored["hits"][0]["needs_review"])
                self.assertFalse((folder/"rows.json").exists())

    def test_dense_kd_class_mapping(self):
        import perception_distill as kd
        teacher=SimpleNamespace(training=False,names={0:"cone",1:"bus"},parameters=lambda:[])
        with self.assertRaises(ValueError):
            kd.Distill(None,teacher,["bus","cone"])
        self.assertIsInstance(kd.Distill(None,teacher,["cone","bus"]),kd.Distill)
