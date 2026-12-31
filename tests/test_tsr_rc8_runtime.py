"""Regression contracts shared by the calibration and production candidate paths."""
import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))

import tsr_rc8 as rc
import tsr_rc8_face as face


def evidence():
    return dict(size=[1920,1080],sha="k",
                primary=[[20,40,60,80,.73,1],[80,40,100,52,.91,5]],
                control=[[22,40,61,80,.27,3]],
                tiles=[dict(rect=[10,20,580,340],
                            boxes=[[10,20,50,60,.86,4],[10,20,50,60,.79,1],
                                   [0,170,30,200,.96,1],[175,146,183,154,.41,0]])])


class RecoveryTests(unittest.TestCase):
    def test_no_tiling_seam_or_duplicate(self):
        hs=rc.cluster(evidence())
        self.assertEqual(len(hs),2)
        self.assertEqual(hs[0]["scores"],dict(primary=.73,control=.27,tile=.86))
        self.assertEqual(hs[1]["box"],[185,166,193,174])
        self.assertTrue(rc.iou(hs[0]["box"],[20,40,60,80])>.90)

    def test_corrupt_view(self):
        for wrong in ([1,1,40,90,float("nan"),0],[1,1,40,90,.6,14],[-5,1,40,90,.9,0]):
            with self.assertRaises(ValueError):
                rc.cluster(dict(evidence(),primary=[wrong]))

    def test_policy_cannot_promote_back(self):
        params=dict(version=rc.POLICY,face=.50,support=.4,cut=.35,isolated_tile=.45)
        hs=[dict(r,face_score=.89) for r in rc.cluster(evidence())]
        normal=rc.select(hs,params,"identity")
        self.assertTrue(normal)
        for r in normal:
            self.assertTrue(r["needs_review"] and r["validation_only"])
            self.assertFalse(r["training_eligible"])
        for changes in (dict(decision="back"),dict(decision="reject"),dict(simulation_only=True)):
            self.assertFalse(rc.select([dict(h,**changes) for h in hs],params,"pin"))
        for changes in (dict(support=-1),dict(version="other"),dict(cut=1)):
            with self.assertRaises(ValueError):
                rc.select(hs,dict(params,**changes),"pin")

    def test_holdout_rejected(self):
        x=np.ones((4,768))
        tr=[dict(country="RO",label=k,split="train") for k in face.REGIONS]
        with self.assertRaises(ValueError):
            face.train_head(x,tr,0)
        with self.assertRaises(ValueError):
            face.operating([.1,.3,.4,.8],tr)

    def test_sigmoid_and_no_hidden_fallback(self):
        x=np.ones((8,768))
        params=dict(centers=np.empty((0,768)),coef=np.zeros(769),version=face.FACE)
        np.testing.assert_allclose(face.predict(x,params),.5)
        with self.assertRaises(ValueError):
            face.predict(x,dict(params,version="stale"))
        with self.assertRaises(ValueError):
            face.predict(x[:,:10],params)

    def test_context_bound_and_nonfatal_weak_evidence(self):
        h=dict(rc.cluster(evidence())[0],face_score=.5)
        cfg=dict(version=rc.POLICY,face=1.,support=.4,cut=.35,isolated_tile=.45,surround=.2)
        with self.assertRaises(ValueError):
            rc.select([h],cfg,"w")
        keep=rc.select([dict(h,surround_score=.01)],cfg,"w")
        self.assertEqual(len(keep),1)
        self.assertEqual(rc.select([dict(h,decision="back",surround_score=1.)],cfg,"w"),[])


@unittest.skipUnless(sys.platform.startswith("linux"),"server training environment")
class ServerTests(unittest.TestCase):
    def test_background_development_panel(self):
        import tsr_rc8_eval as evaluation
        view=rc.cluster(evidence())[0]
        high=dict(view,face_score=.95,surround_score=.99)
        low=dict(view,face_score=.02,surround_score=.01)
        choice,_=evaluation.calibration([
            (dict(country="AT",labels=dict(front=[view["box"]])),[high]),
            (dict(country="BR",labels=dict(front=[])),[low])])
        self.assertEqual((choice["empty"],choice["background_fp"]),(1,0))
        self.assertEqual(choice["measured"]["r"],1.)

    def test_calibration(self):
        import tsr_rc8_eval as evaluation
        hs=[dict(r,face_score=.95 if i==0 else .02) for i,r in enumerate(rc.cluster(evidence()))]
        ref=dict(country="TH",labels=dict(front=[[20,40,60,80]]))
        choice,_=evaluation.calibration([(ref,hs)])
        self.assertEqual(choice["measured"]["p"],1.)
        self.assertEqual(choice["measured"]["r"],1.)
        with self.assertRaises(ValueError):
            evaluation.calibration([(dict(ref,country="RO"),hs)])

    def test_gate_and_oom(self):
        import tsr_rc8_eval as evaluation
        from tsr_rc8_train import checks
        from tsr_acceptance import metric
        a=dict(frame=metric(9,1,1),iou50=metric(9,1,1))
        b=dict(frame=metric(10,0,0),iou50=metric(10,0,0))
        issues=evaluation.regressions(a,dict(production=b))
        self.assertEqual(len(issues),8)
        self.assertEqual(evaluation.regressions(b,dict(production=a)),[])
        for values in [(3040,2550,0),(8124,6112,0),(8100,4900,1)]:
            with self.assertRaises(RuntimeError):
                checks(*values)
        checks(8100,4000,0)

    def test_calibration_separated_by_directory_and_time(self):
        from tsr_rc8_sets import human_split
        rows=[dict(stamp=i*20,group=str(i//10)) for i in range(250)]
        a,b=human_split(rows,[200.])
        self.assertTrue(a and b)
        self.assertFalse({r["group"] for r in a}&{r["group"] for r in b})
        self.assertGreaterEqual(min(abs(x["stamp"]-y["stamp"]) for x in a for y in b),120)
        self.assertGreaterEqual(min(abs(x["stamp"]-200.) for x in a+b),120)


if __name__=="__main__":
    unittest.main()
