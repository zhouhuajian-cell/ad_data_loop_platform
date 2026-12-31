from pathlib import Path
import unittest
import sys
import os
import hashlib
import json
from types import SimpleNamespace
from unittest.mock import patch
from tempfile import TemporaryDirectory
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import fusion_calibration as fc
import perception_fusion as shared
from fit_fusion_calibration import validate


def sample(label="bollard",score=.38):
    return dict(label=label,score=score,box=[20,20,50,60])


class Calibrated(unittest.TestCase):
    def setUp(self):
        self.c=0
        self.im=SimpleNamespace(size=(200,100))
        self.x=np.zeros(1152,dtype="f")
        self.x[0]=1.
        self.t=np.zeros((257,384),dtype="f")
        self.t[:,0]=1.
        self.m=dict(weights=np.r_[np.ones(1),np.zeros(1152)],patch=np.r_[1.,np.zeros(383)],
                    cut=.4,strong=.8,negative=.1,local_cut=.3,dev_positive=5,train_positive=20)
        def features(image):
            self.c+=1
            return self.x,self.t
        self.v=fc.Verifier({"classes":{"bollard": self.m}},features)

    def test_dynamic_support_preserves_hard_limits(self):
        model=shared.Fusion(lambda *_:[sample()],verifier=self.v)
        self.assertEqual(model.review(self.im,["bollard"],[],confidence=.4),[])
        hit,=model.review(self.im,["bollard"],[],confidence=.35)
        self.assertEqual(hit["verification"]["state"],"support")
        self.assertTrue(hit["validation_only"])
        self.assertFalse(hit["training_eligible"])
        self.assertFalse(model.review(self.im,["bollard"],[],similarity=.75,visual=lambda *_:[.74]))

    def test_negative_cannot_remove_primary(self):
        self.x[0]=-1
        self.t[:,0]=-1
        base=[sample(score=.9)]
        model=shared.Fusion(lambda *_:[sample()],verifier=self.v)
        self.assertEqual(model.review(self.im,["bollard"],base),[])
        self.assertEqual(model.conflicts[0]["verification"]["state"],"conflict")
        self.assertEqual(base,[sample(score=.9)])
        self.assertEqual(self.c,1)
        self.assertEqual(model.review(self.im,["speed_bump"],[]),[])
        self.assertEqual(model.conflicts,[])

    def test_missing_class_retains_rc1_and_never_creates_box(self):
        mock=shared.Fusion(lambda *_:[sample("truck",.63)],verifier=self.v)
        self.assertEqual(len(mock.review(self.im,["truck"],[])),1)
        self.assertEqual(self.c,0)
        self.assertFalse(shared.Fusion(lambda *_:[],verifier=self.v).review(self.im,["bollard"],[]))

    def test_calibration_is_tie_safe(self):
        self.assertEqual(fc.select_cut([.7,.7,.4,.4],[1,1,0,0]),(.7,1.,1.))
        with self.assertRaises(ValueError):
            fc.select_cut([.9,.8],[1,1])
        with self.assertRaises(ValueError):
            fc.fit_ridge(np.eye(5),[0,0,0,0,1])
        with self.assertRaises(ValueError):
            fc.select_cut([.7,np.nan,.4,.4],[1,1,0,0])

    def test_disjoint_content_not_just_indices(self):
        part=dict(index="I",dino="D",pins={},rows=[dict(id=0,sha="a")])
        validate([part,dict(part,rows=[dict(id=1,sha="b")])])
        for row in (dict(id=1,sha="a"),dict(id=0,sha="b")):
            with self.assertRaises(ValueError):
                validate([part,dict(part,rows=[row])])

    def test_model_and_queue_identity(self):
        with TemporaryDirectory() as tmp,patch.dict(os.environ,PERCEPTION_FUSION_MODE="shadow",SCENE_HUB_SHA256="1"*64):
            meta=dict(self.m,weights=self.m["weights"].tolist(),patch=self.m["patch"].tolist())
            blob=json.dumps(dict(mode="shadow",version=fc.VERSION,classes={"bollard":meta},
                code=hashlib.sha256(Path(fc.__file__).read_bytes().replace(b"\r\n",b"\n")).hexdigest())).encode()
            file=Path(tmp)/"snapshot.json"
            file.write_bytes(blob)
            pin=hashlib.sha256(blob).hexdigest()
            os.environ["PERCEPTION_FUSION_CALIBRATION_SHA256"]=pin
            contract=shared.contract()
            self.assertIn("bollard",fc.load(file,pin)["classes"])
            os.environ["PERCEPTION_FUSION_CALIBRATION_SHA256"]="b"*64
            with self.assertRaises(ValueError):
                shared.validate(contract)
            file.write_bytes(blob+b" ")
            with self.assertRaises(ValueError):
                fc.load(file,pin)

    def test_exact_patch_and_feature_shapes(self):
        with self.assertRaises(ValueError):
            fc.cells([0,0,40,55],(20,20))
        with self.assertRaises(ValueError):
            self.v.classify(self.im,[sample()],(self.x,self.t[:8]))
        with self.assertRaises(ValueError):
            fc.unit([0.,0.])
