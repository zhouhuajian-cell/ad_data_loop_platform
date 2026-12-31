"""Single-front compatibility, transfer and admission tests. Use the training environment."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_rc8
import tsr_rc8_eval as evaluation
import tsr_rc9_detector as single
import tsr_rc9_chain as queue


class Contracts(unittest.TestCase):
    def test_same_box_different_semantics(self):
        row=dict(size=[1920,1080],primary=[[20,20,60,80,.9,0]],control=[],tiles=[])
        self.assertEqual(tsr_rc8.cluster(row)[0]["tsr_class"],"speed_limit")
        h=tsr_rc8.cluster(dict(row,single_front=True))[0]
        self.assertEqual(h["tsr_class"],single.NAME)
        self.assertEqual(h["box"],[20,20,60,80])
        row["primary"][0][-1]=1
        with self.assertRaises(ValueError):
            tsr_rc8.cluster(dict(row,single_front=True))

    def test_regression_gate(self):
        def rates(p,r):
            return {k:dict(tp=90,fn=10,p=p,r=r) for k in ("frame","iou50")}
        self.assertIn("rc8_front.iou50.r",evaluation.regressions(
            rates(.97,.91),{"rc8_front":rates(.95,.94)}))
        self.assertTrue(evaluation.regressions(rates(.90,.99),{}))
        self.assertTrue(evaluation.regressions(rates(None,.99),{}))

    def test_test_split_never_calibrates(self):
        with self.assertRaises(ValueError):
            evaluation.calibration([(dict(country="RO"),[])])

    def test_missing_predecessor(self):
        from unittest.mock import patch
        with patch.object(queue,"read",return_value={"stage":"failed"}):
            with self.assertRaises(ValueError):
                queue.reference()

    def test_transfer(self):
        import torch
        from ultralytics.nn.tasks import DetectionModel
        from tsr_rc5_detector import architecture
        torch.set_num_threads(1)
        parent=DetectionModel(architecture(),nc=7,verbose=False).eval()
        child=single.transfer(parent).eval()
        with torch.inference_mode():
            im=torch.rand(2,3,192,320)
            a=parent(im)[0]
            b=child(im)[0]
            self.assertEqual(b.shape[1],5)
            torch.testing.assert_close(b[:,:4],a[:,:4])
            torch.testing.assert_close(b[:,4],a[:,4:9].amax(1))
        for h in child.model[-1].cv3:
            module=h[-1]
            x=torch.randn(2,module[0].in_channels,4,5,requires_grad=True)
            z=module(x)
            self.assertEqual(tuple(z.shape),(2,1,4,5))
            z.sum().backward()
            self.assertGreater(x.grad.abs().sum().item(),0)


if __name__=="__main__":
    unittest.main()
