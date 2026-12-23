import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import bump_classifier as head
import train_bump_classifier as training
import perception_pipeline as core
from evaluate_bump_classifier import summarize


class Classifier(unittest.TestCase):
    def test_external_group_and_alignment(self):
        train = [dict(key="a",group="one")]
        val = [dict(key="b",group="two",truth=1,label_source="visual_proxy")]
        output = [dict(key="b",truth=1,before=[dict(scale="local-rubber")],hits=[],score=-.2)]
        report = summarize(train,val,output,0.)
        self.assertEqual(report["changed_frames"],1)
        self.assertEqual(report["reviewed"],0)
        self.assertEqual(report["hits"]["fn"],1)
        for invalid in ([dict(val[0],group="one")],[dict(val[0],truth=0)],val*2):
            with self.assertRaises(ValueError):
                summarize(train,invalid,output,0.)

    def setUp(self):
        self.model = dict(features=head.FEATURES, version=head.VERSION,
                          weights=[1.,0.],bias=0.,threshold=0.)

    def test_selective_and_aligned(self):
        other = dict(label="水马",scale="local-rubber")
        signed = dict(label="减速带",scale="road-context")
        worn = dict(label="减速带",scale="wide")
        rub = dict(label="减速带",scale="local-rubber",box=[2,3,4,5])
        rows = [[other,dict(rub),signed],[],[rub,worn]]
        with patch.object(head,"configured",return_value=self.model), \
             patch.object(head,"features",return_value=np.array([[-1,0],[.25,0]])) as encode:
            head.filter_hits(None,[1,2,3],rows)
            encode.assert_called_once_with(None,[(1,rub["box"]),(3,rub["box"])])
        self.assertEqual(rows,[[other,signed],[],[rub,worn]])
        self.assertEqual(rub["bump_margin"],.25)
        self.assertNotIn("bump_margin",signed)

    def test_disabled_preserves_rows(self):
        rows = [[dict(label="减速带")]]
        with patch.object(head,"configured",return_value=None),patch.object(head,"features") as encoder:
            head.filter_hits(None,[1],rows)
            encoder.assert_not_called()
        self.assertEqual(rows,[[dict(label="减速带")]])

    def test_asset_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"classifier.json"
            file.write_text(json.dumps(self.model))
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            with patch.dict("os.environ",UE5_BUMP_HEAD=str(file)):
                self.assertEqual(core.specialist_paths()["bump_head"],str(file))
            self.assertEqual(head.load(file,digest),self.model)
            with self.assertRaises(ValueError):
                head.load(file,"invalid")
            file.write_text(json.dumps(dict(self.model,features="different")))
            with self.assertRaises(ValueError):
                head.load(file,hashlib.sha256(file.read_bytes()).hexdigest())

    def test_reject_invalid_features(self):
        for x in ([[1]],[[0,float("nan")]]):
            with self.assertRaises(ValueError):
                head.predict(self.model,x)

    def test_grouped_fit_and_membership(self):
        rows=[dict(key=str(i),group=str(i//2),truth=i%2,box=[0,0,1,1]) for i in range(80)]
        x=np.array([[1.,0.] if r["truth"] else [0.,1.] for r in rows])
        keys=[r["key"] for r in rows]
        model,report=training.train(rows,keys,x)
        self.assertEqual(model["groups"],40)
        self.assertEqual(report["grouped_cv"]["tp"],40)
        self.assertEqual(report["grouped_cv"]["fp"],0)
        with self.assertRaises(ValueError):
            training.train(rows,keys[::-1],x)
        with self.assertRaises(ValueError):
            training.train(rows+rows,keys+keys,np.vstack([x,x]))
        with self.assertRaises(ValueError):
            training.fit(x,np.zeros(len(rows)))
