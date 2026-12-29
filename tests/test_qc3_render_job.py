"""Check renderer persistence with real JPEG and isolated test detectors."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace as NS

import cv2
import numpy as np
from tools import render_selected as renderer


class Job(unittest.TestCase):
    def test_review_only(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            frame = root / "sample.jpg"
            cv2.imwrite(str(frame),np.full((160,180,3),128,np.uint8))
            stem = "rc10m_0123456789_000001"
            (root/"in.json").write_text(json.dumps([dict(path=str(frame),stem=stem)]))
            box = [40,40,100,100]
            record = dict(task="0123456789",model="test",sha="source",cut=.89,min_px=24,
                          stem=stem,dets=[dict(bbox=box,shape="square",usable=True)])
            def verify(_,path,objects,cut):
                objects[0]["rc10m_check"] = {"matched":True}
                return hashlib.sha256(Path(path).read_bytes()).hexdigest()
            def save(path,data):
                Path(path).write_text(json.dumps(data))
            client = Mock()
            client.check.return_value = dict(unavailable=False,matched=True,mode="full",
                                             confidence=.81,iou=.8,class_id=4)
            model=Mock()
            model.predict.return_value=[NS(boxes=[])]
            mods = dict(
                rc10m_loop=NS(Inference=Mock,restore=lambda *a:record,materials=lambda *a:[("test","a.png")],
                              verify_render=verify,save=save),
                rc10m_countries=NS(assets=lambda *a:{},normalize=str,check_review=lambda r:None),
                tsr_qc3_cpu=NS(Client=lambda:client),
                auto_qc=NS(_get_model=lambda:model),
                tsr_engine=NS(check_frame=lambda *a:("unchecked",[dict(object_index=0,status="unchecked",
                                reason="no_matching_detection", pixel_check=dict(passed=True))])),
                replace_sign=NS(detect_signs=None,load_sign=lambda x:None,sign_mask=None),
                batch_replace=NS(list_signs=None,std_shape=lambda *a:"square",asset_shape=None),
                tsr_shape_guard=NS(asset_geometry=None),
                tsr_sign_render=NS(render_sign=lambda im,*a,**k:(im,dict(ok=True,bbox=box,renderer="test"))))
            args=["render","--list",str(root/"in.json"),"--jobs-progress",str(root/"progress.json"),
                  "--out",work,"--country","RO"]
            with patch.dict(sys.modules,mods),patch.object(sys,"argv",args):
                renderer.main()
            ann=json.loads((root/"annotations"/(stem+".json")).read_text(encoding="utf8"))
            self.assertFalse(ann["training_eligible"])
            self.assertFalse(ann["quality"]["passed"])
            self.assertEqual(ann["objects"][0]["qc3_check"]["route"],"candidate")
            routes=json.loads((root/"qc3_routes.json").read_bytes())
            self.assertEqual(routes["routes"]["candidate"][0]["output_sha"],record["output_sha"])
            for filename in ("summary.json","progress.json"):
                self.assertEqual(json.loads((root/filename).read_bytes())["square_summary"]["qc3_candidate"],1)
            client.close.assert_called_once()
