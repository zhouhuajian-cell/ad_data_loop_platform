from pathlib import Path
import sys
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_v3
from tsr_mining import CLASSES
from tsr_country import digest


class V3(unittest.TestCase):
    def test_candidate_and_no_fallback(self):
        with TemporaryDirectory() as tmp:
            weight=Path(tmp)/"v3.pt"
            weight.write_bytes(b"candidate")
            sha=digest(weight)
            model=SimpleNamespace(names=dict(enumerate(CLASSES)),predictor=SimpleNamespace(
                device=SimpleNamespace(type="cuda")))
            engine=SimpleNamespace(core=SimpleNamespace(service_endpoint=lambda:None),
                                   detector=lambda _:model)
            runner=tsr_v3.OfflineSigns(engine,weight,sha)
            with patch("tsr_mining.SignMiner.predict",return_value=[[[0,0,10,10,.9,2],[40,40,55,55,.34,2]]]):
                hits,=runner.match([object()])
                self.assertEqual(len(hits),1)
                self.assertTrue(hits[0]["validation_only"])
                self.assertEqual(hits[0]["model_sha256"],sha)
                self.assertFalse(hits[0]["expanded"])
            engine.core.service_endpoint=lambda:"online"
            with self.assertRaises(ValueError):
                tsr_v3.OfflineSigns(engine,weight,sha)
            engine.core.service_endpoint=lambda:None
            weight.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                tsr_v3.OfflineSigns(engine,weight,sha)

    def test_every_axis_required(self):
        for level in ("iou50","frame"):
            for metric in ("p","r"):
                base={k:dict(p=.9,r=.9) for k in ("iou50","frame")}
                candidate={k:dict(p=.95,r=.95) for k in base}
                self.assertEqual(tsr_v3.blockers(base,candidate),["independent_no_sign_truth"])
                self.assertEqual(tsr_v3.blockers(base,candidate,True),[])
                for v in (.89,None,float("nan")):
                    candidate[level][metric]=v
                    self.assertIn(level+"_"+metric,tsr_v3.blockers(base,candidate,True))

    def test_preserve_positives(self):
        import random
        from PIL import Image
        from tsr_v3_prepare import hard_view
        with TemporaryDirectory() as tmp:
            image=Path(tmp)/"src.png"
            Image.new("RGB",(200,100),"white").save(image)
            result=hard_view(image,["0 .5 .2 .45 .3"],Image.new("RGB",(10,10),"red"),random.Random(2))
            self.assertEqual(result.crop((55,5,145,35)).getextrema(),((255,255),)*3)
            self.assertNotEqual(result.getextrema(),((255,255),)*3)
