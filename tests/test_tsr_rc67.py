import sys
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_cascade as flow


class Signs(unittest.TestCase):
    def setUp(self):
        self.frame=np.random.default_rng(40).integers(0,255,(180,320,3),dtype=np.uint8)
        self.high=[30,35,64,88,.89,0]
        self.calls=0

    def model(self,fast,heavy):
        def extra(frame):
            self.calls+=1
            return heavy
        return flow.Cascade(lambda frame:fast,extra,flow.RC6,"frozen")

    def test_fast_primary_runs_every_frame(self):
        model=self.model([self.high],[])
        self.assertEqual(model.detect(self.frame)[0]["branch"],"primary")
        self.assertEqual(self.calls,0)
        self.assertTrue(model.detect(self.frame)[0]["validation_only"])

    def test_no_invented_track_or_eviction(self):
        fast=[self.high]
        model=self.model(fast,[])
        self.assertTrue(model.detect(self.frame,source="a",seconds=0))
        fast.clear()
        self.assertEqual(model.detect(self.frame,source="a",seconds=.1),[])
        self.assertEqual(self.calls,2)

    def test_weak_and_supplement(self):
        model=self.model([[30,35,64,88,.21,0]],[[30,35,64,88,.4,0]])
        self.assertTrue(model.detect(self.frame)[0]["corroborated"])
        self.assertEqual(self.model([],[[30,35,64,88,.4,0]]).detect(self.frame),[])
        self.assertEqual(len(self.model([],[self.high]).detect(self.frame)),1)

    def test_temporal_cutoff_reset(self):
        model=self.model([self.high],[])
        for stamp in (0,.1,.2,.3,.4,.5):
            model.detect(self.frame,source="a",seconds=stamp)
        self.assertEqual(self.calls,2)
        for key,t in (("b",.6),("b",1.),("b",.2)):
            model.detect(self.frame,source=key,seconds=t)
        self.assertEqual(self.calls,5)

    def test_unstable_tracks_force_verification(self):
        fast=[[30,35,64,88,.45,0]]
        model=self.model(fast,[self.high])
        for t in (0,.1):
            boxes=model.detect(self.frame,source="a",seconds=t)
            self.assertEqual(len(boxes),1)
            self.assertEqual(boxes[0]["score"],.45)
        self.assertEqual(self.calls,2)

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux inference stack")
    def test_kd_aligned_teacher_only(self):
        from tsr_rc7_kd import transfer_loss
        import torch
        def tensors(scales):
            n=sum(q*q for q in scales)
            return dict(feats=[torch.zeros(1,1,q,q) for q in scales],
                        scores=torch.rand(1,7,n,requires_grad=True),boxes=torch.rand(1,64,n,requires_grad=True))
        student=tensors([4,2,1])
        teacher=tensors([8,4,2,1])
        a=transfer_loss(student,teacher)
        with torch.no_grad():
            teacher["scores"][:,:,:64].fill_(-10.)
            teacher["boxes"][:,:,:64].fill_(8.)
        b=transfer_loss(student,teacher)
        torch.testing.assert_close(a,b)
        b.backward()
        for k in ("scores","boxes"):
            self.assertIsNone(teacher[k].grad)
            self.assertGreater(student[k].grad.abs().sum().item(),0)
        with self.assertRaises(ValueError):
            transfer_loss(student,tensors([4,2,1]))

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux inference stack")
    def test_no_sequence_across_cut(self):
        from tsr_sequence_set import groups
        rows=[dict(split="val",kind="full",country="DE",path="a/"+str(x)+".jpg")
              for x in (1750000000.,1750000000.1,1750000002.,1750000002.1)]
        actual=list(groups(rows))
        self.assertEqual([len(r[-1]) for r in actual],[2,2])
        self.assertNotEqual(actual[0][1],actual[1][1])

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux inference stack")
    def test_release_blockers(self):
        from tsr_rc67_chain import reasons
        result=dict(phase="trt",blockers={"TH":["frame.r"]},temporal={"DE":dict(failed=["target.iou50.p"])},
                    missing_temporal=["BR"],parity=dict(different=1))
        self.assertEqual(set(reasons(result)),{"TH","temporal","missing_temporal","trt_parity"})
