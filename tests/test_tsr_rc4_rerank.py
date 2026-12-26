import copy
import io
import json
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_rc4_rerank as rank


def proposal(x,score,primary=True,face=.8):
    return dict(box=[x,50,x+20,70],score=score,primary=primary,detail=not primary,
                tsr_class="warning",other_score=.7,other_iou=.6,face_gap=face)


def samples():
    rows=[]
    x=np.zeros((60,1536),dtype=np.float32)
    for i in range(20):
        hits=[proposal(20,.81),proposal(80,.17,False),proposal(120,.57,False,-.5)]
        rows.append(dict(sha=str(i),group="route-"+str(i//2),cc="TH" if i%2 else "AT",
                         width=1000,height=512,gt=[dict(box=h["box"]) for h in hits[:2]],hits=hits))
        x[i*3:i*3+2,0]=1
        x[i*3:i*3+2,768]=1
        x[i*3+2,1]=1
        x[i*3+2,769]=1
    return rows,x


class ProposalRank(unittest.TestCase):
    def test_weak_negatives_and_detail_recovery(self):
        rows,x=samples()
        before=copy.deepcopy(rows)
        features=x.copy()
        params=rank.train(rows,x)
        self.assertFalse(set(params["train_groups"])&set(params["dev_groups"]))
        self.assertEqual(len(params["dev_groups"]),2)
        for part in ("train","dev"):
            report=json.loads(str(params[part+"_metrics"]))
            self.assertEqual(report["selected"]["box"]["tp"],report["frames"]*2)
            self.assertEqual(report["selected"]["box"]["fp"],0)
            self.assertEqual(report["selected"]["box"]["fn"],0)
            self.assertEqual(report["review"],report["frames"])
            self.assertEqual(report["regressions"],[])
        auto,review=rank.split_rows(rows,x,params)
        self.assertTrue(all(len(a)+len(r)==3 for a,r in zip(auto,review)))
        self.assertTrue(all(h["priority"] and h["decision"]=="front" for item in auto for h in item))
        self.assertTrue(all(h["needs_review"] and not h["priority"] for item in review for h in item))
        self.assertEqual(review[0][0]["box"],[120,50,140,70])
        self.assertEqual(review[0][0]["detector_score"],.57)
        self.assertEqual(rows,before)
        np.testing.assert_array_equal(features,x)

    def test_no_development_gradient(self):
        rows,x=samples()
        a=rank.train(rows,x)
        for i,r in enumerate(rows):
            if r["group"] in a["dev_groups"]:
                x[i*3:(i+1)*3]=0
                r["gt"]=r["gt"][:1]
        b=rank.train(rows,x)
        np.testing.assert_allclose(a["coef"],b["coef"],rtol=1e-7)
        self.assertEqual(a["dev_groups"].tolist(),b["dev_groups"].tolist())

    def test_empty_image_and_blind_inference(self):
        rows,x=samples()
        params=rank.train(rows,x)
        raw=io.BytesIO()
        np.savez(raw,**params)
        raw.seek(0)
        inference=dict(rows[0],cc="RO")
        del inference["gt"],inference["group"],inference["sha"]
        with np.load(raw,allow_pickle=False) as restored:
            self.assertEqual(rank.score_rows([inference],x[:3],restored),rank.score_rows(rows,x,params)[:1])
            self.assertEqual(rank.review_rows([inference],x[:3],restored),rank.review_rows(rows,x,params)[:1])
            empty=[dict(inference,hits=[])]
            self.assertEqual(rank.split_rows(empty,x[:0],restored),([[]],[[]]))
        with self.assertRaises(ValueError):
            rank.score_rows(rows,x[:-1],params)
        with self.assertRaises(ValueError):
            rank.score_rows(rows,x,dict(params,threshold=np.nan))
        with self.assertRaises(ValueError):
            rank.score_rows(rows,x,dict(params,version="old"))

    def test_split_guards(self):
        rows,x=samples()
        for bad in (dict(cc="RO"),dict(split="test"),dict(group=""),dict(sha="1")):
            with self.subTest(change=bad),self.assertRaises(ValueError):
                rank.train([dict(rows[0],**bad)]+rows[1:],x)
        with self.assertRaises(ValueError):
            rank.train(rows[:2],x[:6])
        x[0,0]=np.nan
        with self.assertRaises(ValueError):
            rank.train(rows,x)

    def test_one_to_one_threshold_sweep_with_ties(self):
        rows=[([dict(box=[20,50,40,70])],[proposal(20,.8),proposal(22,.8),proposal(40,.5)]),
              ([],[proposal(0,.55)]),([dict(box=[220,40,250,70])],[])]
        for cut,counts in rank._curve(rows,False):
            actual=rank._counts((gt,[h for h in hits if h["score"]>=cut]) for gt,hits in rows)
            self.assertEqual(counts,actual)
        self.assertEqual(rank._counts(rows)["box"]["tp"],1)

    def test_primary_order_preservation(self):
        rows,x=samples()
        params=rank.train(rows,x)
        fixed=dict(params,protect_primary=np.asarray(True),threshold=np.asarray(.5))
        auto,review=rank.split_rows(rows,x,fixed)
        self.assertEqual(auto[0][0]["box"],[20,50,40,70])
        self.assertEqual(len(review[0]),2)
        self.assertEqual(rank.score_rows([],np.empty((0,1536)),params),[])


if __name__=="__main__":
    unittest.main()
