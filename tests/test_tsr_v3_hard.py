import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import tsr_v3_hard as hard


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class HardVariantTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.work = base = Path(temp.name)
        orig,sim,asset=base/"real.jpg",base/"v3.jpg",base/"icon.png"
        self.source=base/"result.jsonl"
        self.qc=base/"qc.jsonl"
        self.out=base/"variants"
        image=np.full((160,240,3),148,np.uint8)
        root=ET.Element("Frame")
        signs=ET.SubElement(root,"TrafficSign")
        for x in (40,150):
            ET.SubElement(signs,"Object",shape="CIRCLE",firstAttribute="BAN",type="NOENTRY",
                          labelType="POS",definition="obvious",isVirtualScene="false",isCovered="Level0",
                          edgePts00X=str(x), edgePts00Y="40",edgePts01X=str(x+64),edgePts01Y="104")
            cv2.circle(image,(x+32,72),32,(0,0,230),-1)
            cv2.rectangle(image,(x+10,65),(x+54,79),(250,250,250),-1)
        xml=orig.with_suffix(".xml")
        ET.ElementTree(root).write(xml)
        cv2.imwrite(str(orig),image)
        cv2.circle(image,(72,72),26,(245,245,245),-1)
        cv2.putText(image,"30",(55,82),0,.8,(0,0,0),3)
        cv2.imwrite(str(sim),image)
        cv2.imwrite(str(asset),image[40:104,40:104])
        self.row=dict(original=str(orig),path=str(sim),sha=sha(orig),output_sha=sha(sim),
                      template=str(asset),asset_sha=sha(asset),xml_sha=sha(xml),
                      idx="A123",group="g",country="AT",renderer="v3-weather-1",
                      src_box=[40,40,104,104],box=[40,40,104,104],
                      code="max_speed",number=30,source_code="Ban_NoEntry",research_only=True)
        self.source.write_text(json.dumps(self.row))

    def test_geometry_and_labels(self):
        row=self.row
        self.qc.write_text(json.dumps(dict(row,accepted=True)))
        summary=hard.generate(self.out,[self.source,self.source],limit=1)
        self.assertEqual(summary["sources"],1)
        self.assertEqual(summary["total"],4)
        records={r["variant"]:r for r in map(json.loads,(self.out/"result.jsonl").read_bytes().splitlines())}
        self.assertEqual(set(records),{"small","low_light","backlight","occlusion"})
        for r in records.values():
            self.assertEqual(r["parent_idx"],"A123")
            self.assertFalse(r["training_eligible"] or r["delivery_eligible"])
            self.assertEqual(r["parent_output_sha"],row["output_sha"])
            for key,digest in (("original","sha"),("path","output_sha")):
                self.assertEqual(sha(Path(r[key])),r[digest])
                self.assertEqual(list(cv2.imread(r[key]).shape[:2][::-1]),r["size"])
            self.assertEqual(len(r["labels"]),2)
            self.assertEqual(r["labels"][1]["box"],r["source_labels"][1]["box"])
        tiny=records["small"]
        self.assertEqual(tiny["size"],[98,65])
        self.assertAlmostEqual(tiny["labels"][1]["box"][0],61.25)
        self.assertIn("size",tiny["hold"])
        self.assertIsNone(tiny["code"])
        self.assertIsNone(tiny["number"])
        self.assertLess(records["occlusion"]["visible_fraction"],1)
        self.assertEqual(records["occlusion"]["labels"][1]["visible_fraction"],1)
        self.assertEqual(records["low_light"]["number"],30)
        self.assertEqual(records["low_light"]["source_code"],"Ban_NoEntry")
        visible=list(map(json.loads,(self.out/"visible.jsonl").read_bytes().splitlines()))
        self.assertTrue(all(r["recognizable"] for r in visible))
        self.assertEqual(len(visible)+summary["held"],4)
        with self.assertRaises(FileExistsError):
            hard.generate(self.out,[self.source])

    def test_skip_failed_parent_and_reject_changed_evidence(self):
        self.qc.write_text(json.dumps(dict(self.row,accepted=False)))
        with self.assertRaisesRegex(ValueError,"no candidate"):
            hard.generate(self.out,[self.source])
        self.assertFalse((self.out/"result.jsonl").exists())
        self.qc.write_text(json.dumps(dict(self.row,accepted=True,output_sha="invalid")))
        with self.assertRaisesRegex(ValueError,"QC alignment"):
            hard.generate(self.work/"bad",[self.source])
        self.qc.unlink()
        Path(self.row["original"]).with_suffix(".xml").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"XML"):
            hard.generate(self.work/"stale",[self.source])

    def test_flat_or_obscured_icon_is_unlabelled(self):
        img=np.full((100,100,3),150,np.uint8)
        label=dict(box=[15,15,80,80],code="Ban_NoEntry",number=None,target=True,clear=True)
        params=dict(scale=[1,1],occluder=None)
        flat=hard.annotation(label,img,params)
        self.assertFalse(flat["recognizable"])
        self.assertIsNone(flat["code"])
        img[25:40]=0
        blocked=hard.annotation(label,img,dict(params,occluder=[40,0,45,100]))
        self.assertFalse(blocked["recognizable"])
        self.assertIn("occluded",blocked["hold"])


if __name__=="__main__":
    unittest.main()
