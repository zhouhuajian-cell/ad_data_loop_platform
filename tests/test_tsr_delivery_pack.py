import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import tsr_country
import tsr_delivery_pack as pack
from tsr_production import update_xml


class Candidate:
    evaluation = True
    pin = "a"*64

    def __init__(self, root):
        self.classes = tsr_country.taxonomy()
        self.material = root/"material.png"
        Image.new("RGBA", (20, 20), "red").save(self.material)
        self.asset_record = dict(approved=False, sha256=tsr_country.digest(self.material))
        self.data = {"routes": {"BR": {"labels": list(self.classes),
                                        "assets": {"Ban_NoEntry": self.asset_record}}}}

    def check_scope(self, country):
        if country != "BR":
            raise ValueError("scope")

    def asset(self, country, code):
        self.check_scope(country)
        return self.material


class DeliveryPack(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.release = Candidate(self.root)
        buf = io.BytesIO()
        Image.new("RGB", (80, 60), "silver").save(buf, "JPEG")
        code = "Ban_NoEntry"
        entry = self.release.classes[code]
        hit = dict(country="BR", tsr_release=self.release.pin, decision="front",
                   fine_score=.93, needs_review=False, box=[5, 10, 30, 34])
        rec = dict(country="BR", release=self.release.pin, code=code, id=entry["id"],
                   shape="circle", box=hit["box"], xml=tsr_country.xml_attributes(entry),
                   asset_sha256=self.release.asset_record["sha256"], review_only=True,
                   mask_iou=.92, geometry_iou=.91, renderer="tsr-sim-2.0.0",
                   source=dict(hit, fine_code="Ban_TurnRight"),
                   verification=dict(hit, fine_code=code, fine_id=entry["id"]))
        tree = ET.fromstring('<Image width="80" height="60"><LabelInfo><TrafficSign Amount="1">'
                             '<Object ID="123" labelType="POS"/></TrafficSign></LabelInfo></Image>')
        self.sample = dict(source="/logs/BR/a.vin", source_sha="b"*64, source_frame=808,
                           jpg=buf.getvalue(), xml=update_xml(tree, 0, rec), record=rec)

    def build(self, *records):
        return pack.build(self.root/"out", records, self.release, "BR")

    def test_isolation_coverage_paths_and_hashes(self):
        self.sample["source"] = "/logs/BR/a/../../../unsafe.vin"
        result = self.build(self.sample, self.sample)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["duplicates"], 1)
        self.assertTrue(result["review_only"])
        self.assertIn("REVIEW_ONLY", Path(result["path"]).name)
        self.assertEqual(result["sha256"], tsr_country.digest(result["path"]))
        self.assertEqual(len(result["coverage"]), 35)
        self.assertEqual(result["coverage"]["Ban_NoEntry"], 1)
        self.assertEqual(result["coverage"]["Other"], 0)
        self.assertEqual(len(result["missing"]), 33)
        with ZipFile(result["path"]) as z:
            report = json.loads(z.read("manifest.json"))
            self.assertTrue(report["review_only"])
            self.assertEqual(len(z.namelist()), 3)
            row = report["samples"][0]
            for tag, key in (("jpg", "jpeg_sha256"), ("xml", "xml_sha256")):
                self.assertNotIn("..", row[tag])
                self.assertEqual(hashlib.sha256(z.read(row[tag])).hexdigest(), row[key])
                self.assertEqual(z.read(row[tag]), self.sample[tag])

    def test_missing_recheck_and_rejected_hits(self):
        for patch_data in ({"needs_review": True}, {"fine_score": .5}, {"country": "TH"},
                           {"decision": "review"}, {"decision": "back"}, {"expanded": True},
                           {"box": [1, 2, 82, 3]}, {"box": [40, 40, 55, 55]},
                           {"fine_code": "Other"}, {"tsr_release": "f"*64}):
            with self.subTest(patch_data=patch_data), self.assertRaises(ValueError):
                sample = copy.deepcopy(self.sample)
                sample["record"]["verification"] = dict(sample["record"]["verification"], **patch_data)
                self.build(self.sample, sample)
        del self.sample["record"]["verification"]
        with self.assertRaises(ValueError):
            self.build(self.sample)
        self.assertFalse(list((self.root/"out").iterdir()))

    def test_xml_and_jpeg_consistency(self):
        for old, new in ((b'width="80"', b'width="88"'), (b'edgePts01X="30"', b'edgePts01X="31"'),
                         (b'Ban_NOENTRY', b'Ban_STOP'), (b'Amount="1"', b'Amount="2"'),
                         (b'isVirtualScene="true"', b'isVirtualScene="false"')):
            self.assertIn(old, self.sample["xml"])
            with self.subTest(old=old), self.assertRaises(ValueError):
                self.build(dict(self.sample, xml=self.sample["xml"].replace(old, new)))
        with self.assertRaises(ValueError):
            self.build(dict(self.sample, jpg=self.sample["jpg"][:60]))
        with self.assertRaises(ValueError):
            self.build(dict(self.sample, xml=self.sample["xml"].replace(
                b'<Object ', b'<Object trafficReduceSubType="ResidentialArea" ')))
        self.sample["record"]["jpeg_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            self.build(self.sample)

    def test_wrong_source_asset_and_empty_input(self):
        with self.assertRaises(ValueError):
            self.build()
        with self.assertRaises(ValueError):
            self.build(dict(self.sample, source="/mnt/logs_new/TH/file.vin"))
        self.release.material.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.build(self.sample)

    def test_no_network_or_link_writes(self):
        with patch.object(Path, "mkdir", side_effect=AssertionError("attempted write")):
            for path in ("//server/share/a", "S:/logs_new/data", self.root/".."/"b"):
                with self.assertRaises(PermissionError):
                    pack.build(path, [self.sample], self.release, "BR")
            if os.name == "posix":
                with self.assertRaises(PermissionError):
                    pack.build("/mnt/logs_new/data", [self.sample], self.release, "BR")
        if os.name == "posix":
            link = self.root/"link"
            link.symlink_to(self.root, target_is_directory=True)
            with self.assertRaises(PermissionError):
                pack.build(link/"out", [self.sample], self.release, "BR")
            self.assertFalse((self.root/"out").exists())


if __name__ == "__main__":
    unittest.main()
