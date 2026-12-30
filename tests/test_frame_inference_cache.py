import hashlib
import tempfile
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from frame_inference_cache import FrameCache

class FrameCacheTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stats={}
        self.store=FrameCache(Path(tmp.name).resolve(),self.stats,"revision")
        self.store.writable=True
        self.addCleanup(self.store.close)
        self.cfg=dict(mode="object",group="a",policy="det",perception_release={"build":"first"},confidence=.35)
        self.meta=[dict(path="img"+str(i),sha256=hashlib.sha256(bytes([i])).hexdigest()) for i in range(3)]
        self.rows=[[],[dict(label="sign",box=[0,0,10,10],score=.88)],[]]
        self.calls=[]
    def detect(self,ids):
        self.calls.append(ids)
        return [self.rows[i] for i in ids]
    def test_isolated(self):
        a=self.store.run(self.cfg,self.meta,self.detect)
        a[1][0]["score"]=.12
        b=self.store.run(dict(self.cfg,group="b",task_name="renamed"),self.meta,self.detect)
        self.assertEqual(len(self.calls),1)
        self.assertEqual(b[1][0]["score"],.88)
        self.assertEqual(self.stats["cache_hits"],3)
        self.meta[0]["sha256"]="a"*64
        self.store.run(self.cfg,self.meta,self.detect)
        self.assertEqual(self.calls[-1],[0])
        for cfg in (dict(self.cfg,confidence=.4),dict(self.cfg,perception_release={"build":"next"}),
                    dict(self.cfg,condition="night"),dict(self.cfg,labels=["other"])):
            self.store.run(cfg,self.meta,self.detect)
            self.assertEqual(self.calls[-1],[0,1,2])
    def test_corrupt(self):
        self.store.run(self.cfg,self.meta,self.detect)
        self.store.db.execute("UPDATE hits SET checksum=x'00'")
        self.store.run(self.cfg,self.meta,self.detect)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.stats["cache_errors"],3)
    def test_failures(self):
        with self.assertRaises(RuntimeError):
            self.store.run(self.cfg,self.meta,lambda _:(_ for _ in ()).throw(RuntimeError()))
        self.store.run(self.cfg,self.meta,self.detect)
        self.assertEqual(self.calls,[[0,1,2]])
    def test_batch_dependent(self):
        self.store.run(self.cfg,self.meta,self.detect,[True]*3,True)
        self.store.run(self.cfg,self.meta,self.detect,[True]*3,True)
        self.store.run(self.cfg,self.meta,self.detect,[True,False,True],True)
        self.assertEqual(self.calls,[[0,1,2],[0,1,2]])
