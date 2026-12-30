import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import tsr_sim_qc3 as audit


class Detector:
    """Fake inference only. Images, hashes, codec and pixel gates are real."""
    def __init__(self, hits=None):
        self.hits = [[40,40,80,80,.75,2]] if hits is None else hits
        self.batches = []

    def predict(self,images,**opts):
        self.batches.append((len(images),opts))
        return [SimpleNamespace(orig_shape=im.shape[:2],
                                boxes=SimpleNamespace(data=SimpleNamespace(cpu=lambda:np.array(self.hits))))
                for im in images]


class QC3Test(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name).resolve()
        self.image=np.full((120,120,3),100,dtype=np.uint8)
        self.original=self.image.copy()
        self.image[48:72,48:72]=120
        self.image[52:56,48:72]=30
        self.row=dict(original=str(self.folder/"src.png"),path=str(self.folder/"out.png"),
                      box=[40,40,80,80],src_box=[42,42,79,79],code="Warning_Child",country="AT",
                      sha=self.save("src.png",self.original),output_sha=self.save("out.png",self.image))

    def save(self,name,img):
        raw=cv2.imencode(Path(name).suffix,img)[1].tobytes()
        (self.folder/name).write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def check(self,model=None,**updates):
        return next(audit.audit([json.dumps(dict(self.row,**updates))],model or Detector()))

    def test_positive_and_boundaries(self):
        net=Detector([[40,40,60,80,.75,4],[80,80,100,100,.99,2]])
        result=self.check(net)
        self.assertTrue(result["accepted"],result)
        self.assertEqual((result["conf"],result["iou"]),(.75,.50))
        self.assertEqual(net.batches[0][1]["imgsz"],1280)
        self.assertFalse(net.batches[0][1]["save"])
        self.assertFalse(self.check(Detector([[40,40,80,80,.7499999,2]]))["accepted"])
        self.assertFalse(self.check(Detector([[40,40,59,80,.90,2]]))["matched"])

    def test_noop_or_background_failure_preserves_model_evidence(self):
        unchanged=self.check(path=self.row["original"],output_sha=self.row["sha"])
        self.assertTrue(unchanged["matched"])
        self.assertFalse(unchanged["pixel_ok"])
        self.assertFalse(unchanged["accepted"])
        changed=self.image.copy()
        changed[:30]=250
        result=self.check(output_sha=self.save("out.png",changed))
        self.assertEqual(result["pixel"]["reason"],"background_changed")
        self.assertFalse(result["accepted"])

    def test_untrusted_inputs_do_not_reorder_batch(self):
        net=Detector()
        lines=[json.dumps(self.row),"bad json",json.dumps(dict(self.row,sha="0"*64)),
               json.dumps(dict(self.row,box=[40,40,39,80])),json.dumps(dict(self.row,path=self.row["original"],
               output_sha=self.row["sha"])),json.dumps(self.row)]
        items=list(audit.audit(lines,net))
        self.assertEqual([r["line"] for r in items],list(range(1,7)))
        self.assertEqual([r["accepted"] for r in items],[True,False,False,False,False,True])
        self.assertEqual([r["reason"] for r in items[1:4]],["invalid_input"]*3)
        self.assertEqual(net.batches[0][0],3)
        self.assertFalse(self.check(output_sha="bad")["matched"])
        self.assertFalse(self.check(src_box=[0,0,25,25])["pixel_ok"])

    def test_batch_failure_retries_single_without_skipping(self):
        class MostlyHealthy(Detector):
            def predict(self,images,**opts):
                if len(images)>1 or images[0][50,50,0]==100:
                    raise RuntimeError("batch failed")
                return super().predict(images,**opts)
        original=dict(self.row,path=self.row["original"],output_sha=self.row["sha"])
        records=list(audit.audit(map(json.dumps,[self.row,original]),MostlyHealthy()))
        self.assertEqual([row["reason"] for row in records],["ok","model_error"])
        self.assertFalse(records[1]["accepted"])

    def test_atomic_output_and_partial_batch(self):
        source=self.folder/"input.jsonl"
        dest=self.folder/"result.jsonl"
        source.write_text((json.dumps(self.row)+"\n")*3)
        before=Path.cwd()
        model=Detector()
        with patch.object(audit,"load_model",return_value=(model,"cpu")):
            stats=audit.run(source,dest,batch=2)
            self.assertEqual(stats["accepted"],3)
            self.assertEqual([batch[0] for batch in model.batches],[2,1])
            self.assertEqual(len(dest.read_bytes().splitlines()),3)
            with self.assertRaises(FileExistsError):
                audit.run(source,dest)
        self.assertEqual(Path.cwd(),before)

    def test_invalid_device_result_and_geometry(self):
        self.assertEqual(self.check(Detector([[0,0,80,80,1.2,2]]))["reason"],"model_error")
        self.assertEqual(self.check(Detector([[0,0,80,80,.9,8]]))["reason"],"model_error")
        self.assertFalse(self.check(Detector([]))["matched"])
        self.assertEqual(self.check(box=[0,0,5000,80])["reason"],"invalid_input")
        self.assertFalse(self.check(box=[40,40,55,55])["pixel_ok"])


if __name__=="__main__":
    unittest.main()
