import csv
import sys
import unittest
from pathlib import Path
import tempfile
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from perception_pose import validate_visual
from scene_enrichment import weighted_report,sample
from scene_mono import ground_proposal
from perception_validation import digest


class RC3(unittest.TestCase):
    def test_bad_pixel_dtype(self):
        import torch
        class Block(torch.nn.Linear):
            def get_dtype(self):
                return self.weight.dtype
        layer=Block(2,2).to(torch.bfloat16)
        validate_visual(layer,torch.bfloat16)
        layer.get_dtype=lambda:torch.uint8
        with self.assertRaises(RuntimeError):
            validate_visual(layer,torch.bfloat16)

    def test_view_geometry(self):
        import cv2,numpy as np
        rotation=cv2.Rodrigues(np.array([[0.,-1.,0.],[0.,0.,-1.],[1.,0.,0.]]))[0].ravel()
        cal=dict(K=[500,0,500,0,500,250,0,0,1],rvec=rotation,tvec=[0,1.5,0],distortion=[0]*5)
        packet=ground_proposal([.4,.2,.6,.65],(1000,500),cal)
        self.assertAlmostEqual(packet["approx_forward_m"],10.)
        self.assertEqual(packet["range_source"],"mono_approx")
        self.assertNotIn("range_m",packet)
        self.assertIsNone(ground_proposal([.1,.2,.3,.45],(1000,500),cal))
        self.assertIsNone(ground_proposal([.1,.2,.3,.65],(1000,500),None))

    def test_inverse_sampling(self):
        rows=[dict(uid=str(i),signals={"gap":int(i<10)},split="test",frames=["a","b"]) for i in range(110)]
        sampled=sample(rows,"seed")
        self.assertEqual(len(sampled),35)
        m=dict(samples=sampled)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"reviews.csv"
            with f.open("w",newline="") as out:
                w=csv.writer(out)
                w.writerow(["uid","scene","truth","reviewer","start_frame","end_frame"])
                for r in sampled:
                    w.writerow([r["uid"],"gap",r["tier"],"test",0,1])
            predicted={r["uid"]:1 for r in sampled}
            report=weighted_report(m,digest(m),"gap","test",f,predicted)
            self.assertAlmostEqual(report["precision"],10/110)
            self.assertTrue(report["insufficient"])
            predicted.pop(sampled[0]["uid"])
            with self.assertRaises(ValueError):
                weighted_report(m,digest(m),"gap","test",f,predicted)

