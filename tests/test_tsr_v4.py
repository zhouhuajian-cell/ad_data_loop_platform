import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_v4
import tsr_mining
from tsr_v4_faces import fit, evidence
from tsr_v4_report import localization


class V4Tests(unittest.TestCase):
    def setUp(self):
        self.policy=dict(primary_margin=.32,detail_margin=.45,detail_threshold=.75,
                         negative_gaps=tsr_v4.NEGATIVE_GAPS,version=tsr_v4.VERSION,components=tsr_v4.COMPONENTS,parent=tsr_v4.PARENT)
        self.model=SimpleNamespace(names=dict(enumerate(tsr_mining.CLASSES)))
        self.img=Image.new("RGB",(1000,600))
        def predict(b,h):
            for i,row in enumerate(h):
                row["rear_margin"]=1 if i==1 else -1
            return np.asarray([[1.,0,0,0],[0.,1,0,0],[0.,0,1,0],[0.,0,0,1],[.8,0,0,0]])
        self.faces=SimpleNamespace(predict=predict)
        self.refiner=SimpleNamespace(refine=lambda b,boxes:[[l+1,t,r,bottom] for l,t,r,bottom in boxes])
        self.runner=tsr_v4.Signs(self.model,self.faces,self.refiner,self.policy)

    def test_integration(self):
        full=[[i*100,100,i*100+30,130,.8,1] for i in range(1,5)]
        with patch.object(tsr_mining.SignMiner,"predict",side_effect=[[full],[[]],[[[120,200,140,220,.9,2]]]]) as calls:
            b,a=self.runner.match([self.img])[0]
        self.assertEqual(calls.call_count,3)
        self.assertEqual(a["box"],[101,100,130,130])
        self.assertEqual(a["detector_box"],[100,100,130,130])
        self.assertTrue(b["detail"])
        self.assertFalse(b["expanded"])
        self.assertEqual(b["box"],[560,248,580,268])
        self.assertTrue(b["triangle_protected"])
        self.assertEqual(a["model_sha256"],b["model_sha256"])

    def test_classifier_fail_closed(self):
        samples=np.repeat(np.eye(4),3,axis=0)
        labels=np.repeat(np.arange(4),3)
        self.assertTrue(np.array_equal(evidence(samples,fit(samples,labels)).argmax(1),labels))
        with self.assertRaises(ValueError):
            fit(samples[:-3],labels[:-3])
        with patch.object(tsr_mining.SignMiner,"predict",side_effect=[[[[1,2,18,34,.9,1]]],[[]],[[]]]):
            with self.assertRaises(ValueError):
                self.runner.match([self.img])
        for key,value in (("version","v2"),("parent","other"),("detail_margin",.2),("primary_margin",float("nan"))):
            with self.assertRaises(ValueError):
                tsr_v4.validate(dict(self.policy,**{key:value}))

    def test_no_legacy_refill(self):
        miner=tsr_mining.SignMiner.__new__(tsr_mining.SignMiner)
        miner.cfg={"expand":True}
        miner.primary=self.model
        miner.release=SimpleNamespace(pin="pin",data={"routes":{"AT":dict(detector="v4")}})
        miner.prompt=None
        miner.specialists={("pin","v4"):self.model}
        miner.v4_pipelines={("pin","v4"):SimpleNamespace(match=lambda images,cut:[[]])}
        self.assertEqual(miner.match([self.img],"AT"),[[]])
        miner.release.data["routes"]["AT"]["addition_floor"]=.5
        with self.assertRaises(ValueError):
            miner.match([self.img],"AT")

    def test_measured_on_common_targets(self):
        gt=[dict(box=[100,100,140,140]),dict(box=[300,300,350,350])]
        pred=[dict(score=.85,box=item["box"]) for item in gt]
        common=localization(dict(v3=[(gt,pred)],v4=[(gt,[dict(score=.9,box=[302,300,349,350])])]))
        self.assertEqual(common["common"],1)
        self.assertAlmostEqual(common["means"]["v4"][0],.06)
        self.assertAlmostEqual(common["means"]["v3"][0],0)
