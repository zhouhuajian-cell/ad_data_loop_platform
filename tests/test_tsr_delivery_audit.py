"""Validate pinned country coverage, asset integrity and local-only reporting."""
import csv
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_delivery_audit as audit
import tsr_country


class DeliveryAudit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=audit._destination(Path.cwd()))
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.manifest = self.root/"manifest.json"
        self.labels = ["Other","Ban_NoPass","Ban_TurnRight","Ban_TurnLeft","max_speed"]
        self.detector = self.file("detectors/v4.pt", b"detector")
        image=np.zeros((80,80,4),np.uint8)
        cv2.circle(image,(40,40),30,(30,0,210,255),-1)
        self.png=cv2.imencode(".png",image)[1].tobytes()
        self.assets={}
        for code in self.labels:
            self.assets[code]=dict(self.file("assets/DE/"+code+".png",self.png),approved=True)
        self.assets["Ban_TurnLeft"]["approved"]=False
        self.head=self.file("heads/DE.pt",b"fixture")
        self.route=dict(detector="v4",labels=self.labels[:],head=self.head,assets=self.assets)
        self.data=dict(version=tsr_country.VERSION,code={},routes={"DE":self.route},
                       detectors={"v4":self.detector},
                       taxonomy=self.file("taxonomy.json",tsr_country.DEFAULT.read_bytes()))

    def file(self,name,content):
        p=self.root/name
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(content)
        return dict(file=name,sha256=tsr_country.digest(p))

    def run_audit(self):
        self.manifest.write_text(json.dumps(self.data),encoding="utf8")
        # Keep these tests CPU-only without a framework-specific checkpoint.
        with patch.object(tsr_country.FineHeads,"load") as load:
            proto=load.return_value
            proto.shape=(len(self.labels),1920)
            proto.isfinite.return_value.all.return_value.item.return_value=True
            load.return_value=(None,None,proto,1,self.labels)
            self.report=audit.audit(self.manifest)
        return {item["code"]:item for item in self.report["rows"]}

    def test_other_missing_and_unapproved(self):
        rows=self.run_audit()
        self.assertEqual(len(rows),35)
        self.assertEqual(rows["Other"]["issues"],["other_excluded"])
        self.assertEqual(rows["Warning_Child"]["issues"],["missing_class","asset_missing"])
        self.assertIn("not_approved",rows["Ban_TurnLeft"]["issues"])
        self.assertTrue(rows["Ban_NoPass"]["simulation_ready"])
        self.assertEqual(rows["max_speed"]["asset"],"invalid_speed")
        self.assertEqual(self.report["summary"]["classified"],4)
        self.assertEqual(self.report["summary"]["simulation_ready"],2)
        self.assertEqual(self.report["countries"]["DE"]["simulation_coverage"],2/34)
        self.assertTrue(self.report["evaluation_only"])
        self.assertFalse(self.report["production_verified"])

    def test_file_and_digest_distinct_from_approval(self):
        (self.root/self.assets["Ban_NoPass"]["file"]).write_bytes(b"tampered")
        (self.root/self.assets["Ban_TurnLeft"]["file"]).unlink()
        self.assets["Ban_TurnRight"]["file"]="assets/AT/Ban_TurnRight.png"
        self.assets["max_speed"]=dict(self.file("assets/DE/invalid.png",b"corrupt"),approved=True)
        rows=self.run_audit()
        self.assertEqual(rows["Ban_NoPass"]["asset"],"digest_mismatch")
        self.assertEqual(rows["Ban_TurnLeft"]["asset"],"missing_file")
        self.assertEqual(rows["Ban_TurnRight"]["asset"],"invalid_path")
        self.assertEqual(rows["max_speed"]["asset"],"invalid_material")
        self.assertEqual(self.report["summary"]["simulation_ready"],0)

    def test_real_head_file_required_and_manifest_labels_match(self):
        self.route["labels"]=self.labels[:-1]
        self.run_audit()
        self.assertEqual(self.report["countries"]["DE"]["head"],"label_mismatch")
        (self.root/self.head["file"]).write_bytes(b"wrong head")
        rows=self.run_audit()
        self.assertIn("head_digest_mismatch",rows["Ban_NoPass"]["issues"])
        self.assertEqual(self.report["summary"]["simulation_ready"],0)
        (self.root/self.head["file"]).unlink()
        self.run_audit()
        self.assertEqual(self.report["countries"]["DE"]["head"],"missing_file")

    def test_detector_and_taxonomy_integrity(self):
        self.detector["sha256"]="x"*64
        self.run_audit()
        self.assertEqual(self.report["summary"]["simulation_ready"],0)
        self.data["taxonomy"]["sha256"]="y"*64
        with self.assertRaises(ValueError):
            self.run_audit()

    def test_utf8_report_and_no_overwrite(self):
        self.run_audit()
        out=self.root/"local"/"result"
        audit.save(self.report,out)
        self.assertEqual(json.loads((out/"coverage.json").read_bytes()),self.report)
        path=out/"coverage.csv"
        self.assertEqual(path.read_bytes()[:3],b"\xef\xbb\xbf")
        with path.open(encoding="utf-8-sig",newline="") as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),35)
        self.assertEqual(rows[0]["name"],"其他类")
        with self.assertRaises(FileExistsError):
            audit.save(self.report,out)

    def test_network_rejected_prior_to_any_creation(self):
        with patch.object(Path,"mkdir") as mkdir:
            for out in (r"\\host\share\out","//host/share/out","smb://host/share/out","../out"):
                with self.subTest(out=out),self.assertRaises(ValueError):
                    audit.save({},out)
            if os.name=="nt":
                with patch("ctypes.windll.kernel32.GetDriveTypeW",return_value=4):
                    with self.assertRaises(ValueError):
                        audit.save({},self.root/"unsafe")
            else:
                mounts="1 0 8:2 / / rw - ext4 /dev/sda rw\n2 1 0:5 / /mnt/remote rw - cifs //host/share rw\n"
                with patch.object(Path,"read_text",return_value=mounts):
                    with self.assertRaises(ValueError):
                        audit.save({},"/mnt/remote/out")
            mkdir.assert_not_called()

    def test_symlink_ancestor_and_file_are_refused(self):
        link=self.root/"link"
        real=self.root/"elsewhere"
        real.mkdir()
        try:
            link.symlink_to(real,target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaises(ValueError):
            audit.save({},link/"sub")
        self.assertFalse((real/"sub").exists())
        (real/"coverage.csv").symlink_to(self.root/"missing")
        self.run_audit()
        with self.assertRaises(FileExistsError):
            audit.save(self.report,real)
        self.assertFalse((self.root/"missing").exists())
