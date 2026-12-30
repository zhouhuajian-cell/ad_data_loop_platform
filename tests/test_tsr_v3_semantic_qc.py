import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_v3_semantic_qc as sem


class Head:
    labels={"AT":["Other","Ban_NoEntry","Ban_Stop"],"CZ":["Other","Ban_Stop","Ban_NoEntry"]}

    def __init__(self):
        self.calls=[]

    def predict(self,cc,crops):
        self.calls.append((cc,len(crops)))
        return [[.02,.95,.03] for _ in crops]


class TestV3SemanticQC(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name).resolve()
        self.src=self.root/"src.png"
        self.out=self.root/"out.png"
        Image.new("RGB",(100,100),"red").save(self.src)
        Image.new("RGB",(100,100),"blue").save(self.out)
        self.row=dict(idx="A123",country="AT",code="Ban_NoEntry",box=[20,20,60,60],
                      original=str(self.src),path=str(self.out),
                      sha=hashlib.sha256(self.src.read_bytes()).hexdigest(),
                      output_sha=hashlib.sha256(self.out.read_bytes()).hexdigest())
        self.model=Head()

    def evaluate(self,rows,reserved=(),batch=4):
        return list(sem.evaluate(map(json.dumps,rows),self.model,set(reserved),batch))

    def test_no_detector_or_source_hints(self):
        rows=[dict(self.row,matched=False,source_code="Ban_Stop"),
              dict(self.row,country="CZ",idx="B123",matched=True,iou=1.0),
              dict(self.row,idx="A78",code="Ban_Turn"),dict(self.row,idx="C789",country="SK"),
              dict(self.row,code="Other")]
        out=self.evaluate(rows)
        self.assertEqual([r["idx"] for r in out],[r["idx"] for r in rows])
        self.assertEqual([r["decision"] for r in out],["support","conflict","uncertain","uncertain","uncertain"])
        self.assertEqual(out[1]["pred"],"Ban_Stop")
        self.assertEqual(out[1]["target_conf"],.03)
        self.assertEqual(self.model.calls,[("AT",1),("CZ",1)])

    def test_calibration_and_overlap(self):
        for probs,reason in [([.8,.1,.1],"head_abstained"),([.3,.6,.1],"low_confidence")]:
            result=sem.decide("Ban_NoEntry",Head.labels["AT"],probs)
            self.assertEqual(result["decision"],"uncertain")
            self.assertEqual(result["reason"],reason)
        out,=self.evaluate([self.row],reserved=[self.row["sha"]])
        self.assertEqual(out["reason"],"head_source_overlap")
        self.assertEqual(out["sha"],self.row["sha"])
        self.assertFalse(self.model.calls)

    def test_digest_and_crop(self):
        self.assertEqual(sem.crop(self.row).size,(46,46))
        rows=[dict(self.row,sha="0"*64),dict(self.row,output_sha="1"*64),dict(self.row,box=[0,0,1,1])]
        for rec in self.evaluate(rows):
            self.assertEqual(rec["reason"],"invalid_input")
            self.assertEqual(rec["decision"],"uncertain")
        self.assertFalse(self.model.calls)

    def test_partial_batch_and_malformed_input(self):
        lines=[json.dumps(self.row),"bad",json.dumps(self.row),json.dumps(self.row)]
        out=list(sem.evaluate(lines,self.model,set(),batch=3))
        self.assertEqual([r["line"] for r in out],[1,2,3,4])
        self.assertEqual(out[1]["reason"],"invalid_input")
        self.assertEqual(self.model.calls,[("AT",2),("AT",1)])
        with self.assertRaises(ValueError):
            sem.decide("Ban_Stop",Head.labels["AT"],[0,.3,float("nan")])

    def test_no_overwrite(self):
        manifest=self.root/"result.jsonl"
        manifest.write_text(json.dumps(self.row))
        dest=self.root/"semantic.jsonl"
        train=self.root/"train.json"
        train.write_bytes(b"[]")
        with patch.object(sem,"TRAIN",train),patch.object(sem,"TRAIN_SHA",hashlib.sha256(b"[]").hexdigest()),patch.object(sem,"IndependentHead",return_value=self.model):
            summary=sem.run(manifest,dest,"cpu")
            self.assertEqual(summary["decisions"],{"support":1})
            self.assertEqual(json.loads(dest.read_bytes())["output_sha"],self.row["output_sha"])
            with self.assertRaises(FileExistsError):
                sem.run(manifest,dest,"cpu")


if __name__=="__main__":
    unittest.main()
