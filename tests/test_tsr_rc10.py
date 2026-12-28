"""RC10 isolated experiment contracts. Run in the frozen Linux TSR environment."""
import sys
from pathlib import Path
import unittest
from collections import Counter
from unittest.mock import patch
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_rc10_chain as chain
from tsr_rc10_scope import similar
from tsr_rc10_regions import clean
from tsr_rc10_data import make_plan
from tsr_rc10_detector import transform,Arm
from tsr_rc10_compare import gates


class Contracts(unittest.TestCase):
    def test_not_background_only(self):
        im=np.zeros((20,20))
        a=[(1,0,0,10,10),(1,20,20,30,30)]
        self.assertTrue(similar((im,a),(im,a[::-1])))
        self.assertFalse(similar((im,a),(im,[a[1],a[1]])))
        self.assertFalse(similar((im,a),(im+40,a)))
        self.assertFalse(similar((im,a),(im,[a[0]])))

    def test_review_context_conflict(self):
        self.assertFalse(clean((0,0,50,60),[(53,42,80,70)]))
        self.assertTrue(clean((0,0,40,40),[(60,60,70,70)]))

    def test_plan(self):
        rows=[dict(name=str(i),country="BR" if i%3 else "TH",route=str(i%8),event=str(i//5),
                   split="train",kind="full",boxes=1) for i in range(72)]
        for kind in ("negative","weak"):
            rows.append(dict(rows[0],name=kind,kind=kind,boxes=int(kind=="weak"),reviewer="assistant_visual"))
        plan,stats=make_plan(rows,50)
        self.assertEqual(plan,make_plan(rows[::-1],50)[0])
        counts=Counter(x for p in plan for x in p)
        self.assertEqual(len(counts),74)
        self.assertLessEqual(max(counts.values()),4)
        self.assertEqual([len(p) for p in plan],[50]*3)
        for key,value in (("country","RO"),("split","val"),("boxes",0)):
            with self.assertRaises(ValueError):
                make_plan([dict(rows[0],**{key:value})]+rows[1:],50)

    def test_resize(self):
        import torch
        for i in range(3):
            batch=dict(img=torch.ones((1,3,224,320)),bboxes=torch.tensor([[.5,.5,1.,1.]]))
            transform(batch,"image",i)
            x,y,w,h=batch["bboxes"][0]
            pixels=torch.nonzero(batch["img"][0,0]>.9)
            a,b=batch["img"].shape[-2:]
            self.assertAlmostEqual(float((x-w/2)*b),int(pixels[:,1].min()),places=4)
            self.assertAlmostEqual(float((y+h/2)*a),int(pixels[:,0].max())+1,places=4)
            self.assertLessEqual(a*b,224*320)

    def test_gate(self):
        def item(v):
            return {name:dict(p=v,r=v,tp=90,fn=10) for name in ("frame","localized","iou50","iou75","iou85")}
        self.assertFalse(gates(item(.93),dict(old=item(.91))))
        self.assertTrue(gates(item(.9),{}))
        new=item(.96)
        new["iou85"]["r"]=.89
        self.assertIn("old.iou85.r",gates(new,dict(old=item(.91))))

    def test_queue(self):
        with patch.object(chain.subprocess,"check_output",return_value="active"):
            self.assertIn("tsr7-last1",chain.waiting())
        with patch.object(chain.subprocess,"check_output",side_effect=["inactive"]*len(chain.WAIT)+["9300"]):
            self.assertEqual(chain.waiting(),["gpu_headroom"])
        with self.assertRaises(ValueError):
            Arm("latest")


if __name__=="__main__":
    unittest.main()
