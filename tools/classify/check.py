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
        for bad in [
            dict(labels=[]),
            dict(labels=["A","A"]),
            dict(labels=["未命中"]),
            dict(labels=["其他"]),
            dict(labels=["高速"],strategy="balanced"),
            dict(labels=["A","未命中"],single_target=False),
            dict(interval={"unit":"h","value":0}),
            dict(strategy="quota",targets={}),
            dict(labels=["<bad>","x"]),
        ]:
            with self.assertRaises(ValueError):
                cc.config(dict(self.cfg,**bad))

    def test_single_target(self):
        cfg=cc.config(dict(labels=["高速"],strategy="all",interval=dict(unit="frame",value=300)))
        self.assertTrue(cfg["single_target"])
        self.assertFalse(cfg["multi"])
        self.assertEqual(cfg["labels"],["高速","未命中"])
        sibs,exhaustive=cc.sibling_negatives("高速")
        self.assertIn("城市道路",sibs)
        self.assertTrue(exhaustive)
        sibs_sp,ex_sp=cc.sibling_negatives("施工")
        cfg_grp=cc.config(dict(labels=["高速"],group="g123",group_name="欧洲标牌清洗",interval=dict(unit="frame",value=300)))
        self.assertEqual(cfg_grp["group"],"g123")
        self.assertEqual(cfg_grp["group_name"],"欧洲标牌清洗")
        rows=[
            {"classes":["高速"]},
            {"classes":["未命中"]},
            {"classes":["高速"]},
            {"classes":["未命中"]},
            {"classes":["高速"]},
            {"classes":["高速"]},
        ]
        self.assertEqual(cc.selected(rows,cfg),{0:["高速"],2:["高速"],4:["高速"],5:["高速"]})
        st={"config":cfg}
        cc.summarize(st,rows)
        self.assertEqual(st["hit_count"],4)
        self.assertEqual(st["selected_count"],4)
        cfg_q=cc.config(dict(labels=["高速"],strategy="quota",targets={"高速":2},interval=dict(unit="frame",value=300)))
        self.assertEqual(cfg_q["targets"],{"高速":2,"未命中":0})
        picked=cc.selected(rows,cfg_q)
        self.assertEqual(len(picked),2)
        self.assertTrue(all(v==["高速"] for v in picked.values()))

    def test_exclude_other_and_balance(self):
        rows=[{"classes":["A"]} for _ in range(12)]+[{"classes":["B"]} for _ in range(3)]
        self.cfg["strategy"]="balanced"
        self.assertEqual(list(cc.selected(rows,self.cfg)),[2,6,10,12,13,14])
        self.assertEqual(cc.selected(rows[:12],self.cfg),{})
        self.cfg.update(strategy="quota",targets={"A":4,"B":6})
        self.assertEqual(len(cc.selected(rows,self.cfg)),7)

        # When exclude_other=True, 0 frames in '其他' must not zero out balanced selection
        cfg_fb=cc.config(dict(scheme="特殊场景",labels=["施工","事故","其他"],exclude_other=True,
                              strategy="balanced",interval=dict(unit="frame",value=1)))
        rows_fb=[{"classes":["施工"]} for _ in range(4)]+[{"classes":["事故"]} for _ in range(2)]
        picked_fb=cc.selected(rows_fb,cfg_fb)
        self.assertEqual(len(picked_fb),4)
        cfg_fb_q=cc.config(dict(scheme="特殊场景",labels=["施工","事故","其他"],exclude_other=True,
                                strategy="quota",targets={"施工":2,"事故":2},interval=dict(unit="frame",value=1)))
        self.assertEqual(cfg_fb_q["targets"]["其他"],0)
        self.assertEqual(len(cc.selected(rows_fb+[{"classes":["其他"]}],cfg_fb_q)),4)

    def test_multi_and_chunked_encode(self):
        self.assertEqual(w.scores_to_labels([.12,.116,.04],True)[0],[0,1])
        self.assertEqual(w.scores_to_labels([.12,.116,.04],False)[0],[0])
        rows=[{"classes":["A","B"]},{"classes":["A"]}]
        self.cfg.update(strategy="quota",targets={"A":1,"B":1})
        self.assertEqual(cc.selected(rows,self.cfg),{1:["A"],0:["B"]})

        class FakeModel:
            def texts(self,items):
                assert len(items)<=8
                return np.ones((len(items),4),dtype=np.float32)
            def call(self,op,**kw):
                return {"value":kw["text"]}
        vecs=w.encode_texts(FakeModel(),[f"c{i}" for i in range(19)])
        self.assertEqual(vecs.shape,(19,4))
        pos,negs=w.build_prompts(FakeModel(),cc.config(dict(labels=["高速"],interval=dict(unit="frame",value=1))))
        self.assertEqual(len(pos),2)
        self.assertEqual(len(negs),2)
        pos_open,negs_open=w.build_prompts(FakeModel(),cc.config(dict(labels=["收费站"],interval=dict(unit="frame",value=1))))
        self.assertEqual(len(negs_open),2)
        self.assertTrue(all("收费站" not in p for p in negs_open))

    def test_batch_correct_and_fallback_view(self):
        cfg=cc.config(dict(labels=["雨天"],strategy="all",interval=dict(unit="frame",value=1)))
        rows=[
            dict(path="/mnt/logs_new/a.jpg",sha256="1"*64,width=100,height=80,ext="jpg",
                 scores=[0.11,0.14],model_classes=["未命中"],ambiguous=True),
            dict(path="/mnt/logs_new/b.jpg",sha256="2"*64,width=100,height=80,ext="jpg",
                 scores=[0.10,0.15],model_classes=["未命中"],ambiguous=False),
        ]
        for r in rows:
            cc.row_labels(r,cfg["labels"],["未命中"])
        st=dict(id="c"*32,config=cfg,created=1.0,state="review",scanned=2)
        cc.summarize(st,rows)
        with tempfile.TemporaryDirectory() as tmp,patch.object(screen,"ROOT",Path(tmp)):
            folder=screen.job(st["id"])
            folder.mkdir()
            cc.put(folder/"config.json",cfg)
            cc.put(folder/"rows.json",rows)
            cc.put(folder/"status.json",st)
            # Even when subset=True, explicitly viewing '未命中' returns all unmatched rows
            _,unmatched_rows=api.view(screen,st["id"],label="未命中",subset=True)
            self.assertEqual(len(unmatched_rows),2)
            res=api.batch_correct(screen,dict(
                id=st["id"],
                items=[dict(number=0,sha256="1"*64),dict(number=1,sha256="2"*64)],
                classes=["雨天"],
            ))
            self.assertEqual(res["updated"],2)
            st2,hit_rows=api.view(screen,st["id"],subset=True)
            self.assertEqual(st2["hit_count"],2)
            self.assertEqual(len(hit_rows),2)
            fb=cc.load(folder/"classification-feedback.json")
            self.assertEqual(fb["1"*64],["雨天"])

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
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.object(screen,"ROOT",p):
                with self.assertRaises(ValueError):api.job(screen,"../config.json")
                with self.assertRaises(ValueError):api.job(screen,"b"*32)
                body=dict(self.cfg,directories=["/tmp"])
                with self.assertRaises(ValueError):api.create(screen,body)


if __name__=="__main__":
    unittest.main()
