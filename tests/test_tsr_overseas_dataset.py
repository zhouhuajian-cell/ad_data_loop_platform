import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_overseas_dataset import full_split, convert, verify_parent, regressions
from tsr_overseas_audit import inspect

TRI = '<Object shape="TRIANGLE" labelType="POS" edgePts00X="50" edgePts00Y="10" edgePts01X="90" edgePts01Y="90" edgePts02X="10" edgePts02Y="90"/>'

class Inputs(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.source=self.root/"overseas"

    def add(self,name,body=TRI):
        from PIL import Image
        xml=self.source/name
        xml.parent.mkdir(parents=True,exist_ok=True)
        xml.write_text(f"<Image><LabelInfo><TrafficSign>{body}</TrafficSign></LabelInfo></Image>")
        Image.new("RGB",(100,100)).save(xml.with_suffix(".jpg"))
        return xml

    def test_geometry(self):
        path=self.add("01_DE_a/1.xml")
        self.assertEqual(inspect(path)["legacy_tight"],1)
        self.assertEqual(convert(path,100,100,lambda _:2)[0],["2 0.500000 0.500000 0.800000 0.800000"])

    def test_split(self):
        self.add("01_AT_a/1.xml")
        self.add("02_AT_b/2.xml")
        self.add("03_AT_pre-label/3.xml")
        self.add("04_AT_simulation/4.xml")
        self.add("01_ID_flat/5.xml")
        self.add("01_AT_a/6.xml","")
        self.add("01_AT_a/7.xml",TRI.replace("POS","QPOS"))
        (self.source/"01_AT_a/Context.xml").write_text("ignored")
        train,val=full_split(self.source,self.root,lambda _:2)
        self.assertEqual([i[1][0].stem for i in train],["1","5"])
        self.assertEqual([i[1][0].stem for i in val],["2"])
        self.assertTrue(json.loads((self.root/"overseas_splits.json").read_text())["ID"]["external_validation_required"])
        self.assertEqual(len(json.loads((self.root/"overseas_quarantine.json").read_text())),2)

    def test_single_capture_not_validation(self):
        self.add("01_AT_a/1.xml")
        with self.assertRaises(ValueError):
            full_split(self.source,self.root,lambda _:1)

    def test_more_than_old_cap(self):
        for i in range(601):
            self.add(f"01_DE_a/{i}.xml")
        self.add("02_DE_b/1.xml")
        train,val=full_split(self.source,self.root,lambda _:2)
        self.assertEqual((len(train),len(val)),(601,1))

    def test_parent(self):
        model=self.root/"a.pt"
        model.write_bytes(b"weights")
        manifest=self.root/"sources.json"
        manifest.write_text(json.dumps([dict(group="road",sha="123",split="train")]))
        sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
        (self.root/"eval_report.json").write_text(json.dumps(dict(
            sha256=sha(model),sources_sha256=sha(manifest))))
        self.assertEqual(verify_parent(model),sha(model))
        now=self.root/"next.json"
        for group,digest in (("road","xyz"),("renamed","123")):
            now.write_text(json.dumps([dict(group=group,sha=digest,split="validation")]))
            with self.assertRaises(ValueError):
                verify_parent(model,now)
        model.write_bytes(b"stale")
        with self.assertRaises(ValueError):
            verify_parent(model)

    def test_no_aggregate_override(self):
        before = {"BR":dict(precision=.75,recall=.6)}
        after = {"BR":dict(precision=.8,recall=.59)}
        self.assertEqual(regressions(before,after,["BR","ID"]),
                         {"BR":["recall"],"ID":["missing_precision","missing_recall"]})
