from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_box_fit import relative_fit
from tsr_size_report import geometry
from tsr_v3_weak import consistent


class Fit(unittest.TestCase):
    def test_center_and_edges(self):
        gt=dict(box=[200,150,300,250])
        hits=[dict(box=[203,154,303,254],score=.9)]
        d=geometry([([gt],hits),([gt],[])])
        self.assertEqual(d["center_px"]["mean"],5)
        self.assertEqual(d["abs_width_error"]["mean"],0)
        self.assertEqual(d["edge_px"]["mean"],3.5)
        self.assertEqual(d["unmatched25"],1)

    def test_box_gradient(self):
        import torch
        gt=torch.tensor([[5.,5.,15.,15.]])
        self.assertEqual(relative_fit(gt,gt).item(),0)
        for width,direction in [(5.,-1),(20.,1)]:
            x=torch.tensor([[10.-width/2,5,10.+width/2,15]],requires_grad=True)
            loss=relative_fit(x,gt).sum()
            loss.backward()
            self.assertGreater(loss.item(),0)
            self.assertGreater(x.grad[0,2].item()*direction,0)

    def test_consensus(self):
        good=dict(tsr_class="warning",box=[10,20,70,80])
        self.assertTrue(consistent([good],[good]))
        self.assertFalse(consistent([good],[dict(good,box=[10,20,40,80])]))
        self.assertFalse(consistent([good],[dict(good,tsr_class="guide")]))
        self.assertFalse(consistent([good],[good,good]))
        self.assertFalse(consistent([],[]))
