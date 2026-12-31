import sys,json,zipfile,io,unittest,os,tempfile,hashlib
from pathlib import Path
from unittest.mock import patch
sys.path.extend(["/opt/ue5_synth/dashboard","/opt/ue5_synth/tools"])
import frame_screen as screen
import classify_common as cc,classification_api as api,classify_worker as w
import numpy as np

class TestClassification(unittest.TestCase):
    def setUp(self):
        self.cfg=cc.config(dict(scheme="交通状态",labels=["A","B"],multi=True,interval=dict(unit="frame",value=1)))
    def test_bad_input(self):
        for bad in [dict(labels=["A","A"]),dict(labels=["X"]),dict(interval={"unit":"h","value":0}),dict(strategy="quota",targets={}),dict(labels=["<bad>","x"])]:
            with self.assertRaises(ValueError):cc.config(dict(self.cfg,**bad))

    def test_balance(self):
        rows=[{"classes":["A"]} for _ in range(12)]+[{"classes":["B"]} for _ in range(3)]
        self.cfg["strategy"]="balanced"
        self.assertEqual(list(cc.selected(rows,self.cfg)),[2,6,10,12,13,14])
        self.assertEqual(cc.selected(rows[:12],self.cfg),{})
        self.cfg.update(strategy="quota",targets={"A":4,"B":6})
        self.assertEqual(len(cc.selected(rows,self.cfg)),7)

    def test_multi(self):
        self.assertEqual(w.scores_to_labels([.12,.116,.04],True)[0],[0,1])
        self.assertEqual(w.scores_to_labels([.12,.116,.04],False)[0],[0])
        rows=[{"classes":["A","B"]},{"classes":["A"]}]
        self.cfg.update(strategy="quota",targets={"A":1,"B":1})
        self.assertEqual(cc.selected(rows,self.cfg),{1:["A"],0:["B"]})

    def test_7b_guard(self):
        class TestJudge:
            def vote(self,images,question,swap=False,**k):return [.8,.1,.1]
        self.assertIsNone(w.vote(TestJudge(),[], "x"))

    def test_coverage(self):
        folder=Path("test/bench")
        st=cc.load(folder/"status.json")
        rows=cc.load(folder/"rows.json")
        self.assertEqual(len(rows),71)
        self.assertEqual(st["state"],"review")
        self.assertEqual(sum(st["candidate_counts"].values()),71)
        self.assertTrue(all(len(r["classes"])==1 for r in rows))
        self.assertGreater(sum(r.get("review7b") in ("分歧或证据不足","支持") for r in rows),0)

    def test_export(self):
        class Handler:
            def send_response(self,n):assert n==200
            def send_header(self,*a):pass
            def end_headers(self):pass
        st=cc.load(Path("test/bench/status.json"))
        st["id"]="a"*32
        rows=cc.load(Path("test/bench/rows.json"))
        h=Handler()
        with tempfile.TemporaryDirectory() as tmp,patch.object(screen,"ROOT",Path(tmp)):
            folder=screen.job(st["id"])
            folder.mkdir()
            cc.put(folder/"config.json",st["config"])
            cc.put(folder/"status.json",st)
            cc.put(folder/"rows.json",rows)
            st,rows=api.view(screen,st["id"])
        for mode in ("paths","images"):
            h.wfile=io.BytesIO()
            api.download(h,screen,st,rows[:3],mode)
            with zipfile.ZipFile(h.wfile) as z:
                self.assertEqual(len(z.read("分类汇总.csv").decode("utf-8-sig").splitlines()),4)
                files=[n for n in z.namelist() if n.endswith(".jpg")]
                self.assertEqual(len(files),3 if mode=="images" else 0)
                if files:self.assertEqual(hashlib.sha256(z.read(files[0])).hexdigest(),rows[0]["sha256"])
    def test_sandbox(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.object(screen,"ROOT",p):
                with self.assertRaises(ValueError):api.job(screen,"../config.json")
                with self.assertRaises(ValueError):api.job(screen,"b"*32)
                body=dict(self.cfg,directories=["/tmp"])
                with self.assertRaises(ValueError):api.create(screen,body)

if __name__=="__main__":unittest.main()
