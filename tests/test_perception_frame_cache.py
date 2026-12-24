import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import perception_frame_cache as cache
from perception_hub import UnifiedEngine


class Backend:
    def __init__(self):
        self.cache={}
        self.counts={}
        self.calls=[]

    def run(self,op,params,arr):
        self.calls.append((op,params,arr))
        if op=="detect":
            return dict(names=["a"]),[np.array([[0,0,1,1,0.8,0]],np.float32) if a[0,0,0] else np.empty((0,6),np.float32) for a in arr]
        if op=="image":
            return {},[arr[0][:,:,0,0].astype(np.float32)]
        if op=="ground":
            return dict(hits=[dict(label=next(iter(params["labels"])),score=.9,box=[0,0,1,1])]),[]
        if op=="describe":
            return {},[np.ones((len(arr),3,4),np.float32)]
        return {},[]


class FrameOutputs(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"results.sqlite"
        self.scope=dict(models={"x":"weight1","y":"weight2"},ground="x",describe="y",half=True)
        self.backend=Backend()
        self.db=cache.FrameCache(self.path,self.scope)
        self.addCleanup(self.db.close)
        self.params=dict(weight="x",prompts=["a","b"],options=dict(imgsz=960,conf=.25))
        self.a,self.b,self.c=[np.full((4,4,3),i,np.uint8) for i in range(3)]

    def run_op(self,frames,params=None,refresh=False):
        return self.db.run(self.backend,"detect",params or self.params,frames,refresh)

    def test_partial_empty_reorder_and_duplicates(self):
        self.run_op([self.a,self.b,self.c])
        _,boxes=self.run_op([self.c,self.a,self.a])
        self.assertEqual([len(x) for x in boxes],[1,0,0])
        self.assertEqual(len(self.backend.calls),1)
        d=self.b.copy()
        d[1,1,1]+=1
        self.run_op([self.b,self.a,d])
        self.assertTrue(all(np.array_equal(frame,d) for frame in self.backend.calls[-1][2]))
        self.assertEqual(self.db.stats["detect_padding"],2)
        self.assertEqual(self.db.stats["detect_hits"],5)
        self.assertEqual(self.db.stats["detect_misses"],4)
        self.run_op([self.b,self.a,d],refresh=True)
        self.assertEqual(len(self.backend.calls),3)

    def test_condition_and_build_drift(self):
        self.run_op([self.a])
        for change in [dict(weight="y"),dict(prompts=["b","a"]),dict(options=dict(imgsz=1280,conf=.25)),
                       dict(options=dict(imgsz=960,conf=.3)),dict(options=dict(imgsz=960,conf=.25,half=True))]:
            self.run_op([self.a],dict(self.params,**change))
        self.scope["models"]["x"]="upgraded"
        self.run_op([self.a])
        self.run_op([self.a,self.b])
        self.assertEqual(len(self.backend.calls),8)
        self.run_op([self.a,self.b[:3]])
        self.run_op([self.a,self.b[:3]])
        self.assertEqual(len(self.backend.calls),10)

    def test_cold_restart_and_corruption(self):
        self.run_op([self.a])
        other=cache.FrameCache(self.path,self.scope)
        other.run(self.backend,"detect",self.params,[self.a])
        self.assertEqual(len(self.backend.calls),1)
        other.close()
        with self.db.db:
            self.db.db.execute("UPDATE results SET data=x'00'")
        self.run_op([self.a])
        self.assertEqual(len(self.backend.calls),2)
        self.assertEqual(self.db.stats["corrupt"],1)
        self.db.db.close()
        self.run_op([self.a])
        self.assertEqual(len(self.backend.calls),3)

    def test_specialist_role_and_operators_always_execute(self):
        engine=UnifiedEngine(self.backend,Mock(child=None),self.db)
        for r in ("production","production","review","review"):
            engine.run("detect",dict(self.params,_policy=r),[self.a])
        self.assertEqual(len(self.backend.calls),3)
        for op in ("bump_scores","marking_mask","fork_hits","verify","score"):
            for _ in range(2):
                engine.run(op,dict(_policy="production"),[self.a])
        self.assertEqual(len(self.backend.calls),13)

    def test_features_and_grounding_order(self):
        for dtype in (np.float16,np.float32):
            a=np.stack([self.a,self.b]).astype(dtype)
            self.db.run(self.backend,"image",dict(name="x",keys=["pixel_values"]),[a])
        self.assertEqual(len(self.backend.calls),1)
        for labels in ({"a":"alpha","b":"bravo"},{"b":"bravo","a":"alpha"}):
            for _ in range(2):
                meta,_=self.db.run(self.backend,"ground",dict(labels=labels,threshold=.3),[self.a])
                self.assertEqual(meta["hits"][0]["label"],next(iter(labels)))
        for _ in range(2):
            self.db.run(self.backend,"describe",{},[self.a,self.b])
        self.assertEqual(len(self.backend.calls),4)

    def test_incomplete_results_and_limits(self):
        with self.assertRaises(ValueError):
            self.db.run(Mock(run=Mock(return_value=({},[]))),"detect",self.params,[self.a])
        self.assertEqual(self.db.size,0)
        self.db.limit=450
        for i in range(5):
            self.run_op([self.b+i])
        self.assertLessEqual(self.db.size,450)
        self.assertGreater(self.db.stats["evicted"],0)
