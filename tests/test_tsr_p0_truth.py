import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import cv2
import numpy as np

from tools import tsr_p0_truth as truth


class TruthTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.rel = "20260201_overseas_tsr_DE_2/DE/20260101-1_LYNK01_DE_2M_TLTS_2/1767225600.003.xml"
        self.xml = self.root / self.rel
        self.xml.parent.mkdir(parents=True)
        self.jpg = self.xml.with_suffix(".jpg")
        self.jpg.write_bytes(cv2.imencode(".jpg", np.zeros((1184, 2912, 3), np.uint8))[1].tobytes())
        self.fid = truth._sha(self.jpg.read_bytes())
        self.tree = ET.fromstring('<Image><LabelInfo><TrafficSign Amount="2"/>'
                                  '<MissedLabel Amount="0"/></LabelInfo></Image>')
        self.group = self.tree.find("LabelInfo/TrafficSign")
        for i, speed in enumerate(("50.00", "70")):
            ET.SubElement(self.group, "Object", ID=str(i), shape="CIRCLE", firstAttribute="LIMIT",
                          LimitType="SPEED", type="MAXSPEED", LimitTypeOverseas="no",
                          definition="obvious", labelType="POS", isCovered="Level0",
                          isVirtualScene="false", fValue=speed, edgePts00X=str(10.5 + 50*i),
                          edgePts00Y="10", edgePts01X=str(46.5 + 50*i), edgePts01Y="46")
        self.xml.write_bytes(ET.tostring(self.tree))
        self.index()

    def index(self, split="train", rel=None, country="DE"):
        rel = rel or self.rel
        selected = {self.fid: dict(country=country, path=rel[:-4]+".jpg", split=split)}
        (self.root / "sources.json").write_text(json.dumps(dict(selected=selected)))
        row = [rel, truth._sha(self.xml.read_bytes()), self.fid]
        (self.root / "copies.jsonl").write_text((json.dumps(row) + "\n") * 2)

    def test_cli(self):
        data = truth.collect(self.root, self.root)
        frame, = data["frames"]
        self.assertEqual(frame["timestamp_ms"], 1767225600003)
        self.assertEqual(frame["country"], "DE")
        target, = frame["targets"]
        self.assertEqual(target["box"], [10, 10, 47, 46])
        self.assertRegex(target["target_id"], "^[0-9a-f]{64}$")
        source = data["truth"][self.fid]
        self.assertTrue(source["trusted"] and source["complete"])
        self.assertEqual(source["objects"][0]["bbox"], target["box"])
        self.assertEqual(source["objects"][1]["class"], "speed_limit_70")
        out = self.root / "out.json"
        with patch("sys.argv", ["tsr_p0_truth.py", str(out)]), patch.object(truth, "collect", return_value=data):
            truth.main()
            self.assertEqual(json.loads(out.read_bytes()), data)
            with self.assertRaises(FileExistsError):
                truth.main()

    def test_wrong_origin(self):
        for kwargs in (dict(split="val"), dict(country="RO"),
                       dict(rel=self.rel.replace("DE_2/", "DE_pre-label_2/")),
                       dict(rel=self.rel.replace("LYNK01", "LYNK02")),
                       dict(rel=self.rel.replace(".003", ".03"))):
            self.index(**kwargs)
            self.assertEqual(truth._candidates(self.root), [])

    def test_digest_checks(self):
        self.xml.write_bytes(self.xml.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            truth.collect(self.root, self.root)
        self.index()
        self.jpg.write_bytes(b"wrong image")
        with self.assertRaises(ValueError):
            truth.collect(self.root, self.root)

    def test_size(self):
        with patch.object(truth, "SIZE", (2912, 1200)), self.assertRaises(ValueError):
            truth.collect(self.root, self.root)
        self.tree.set("width", "4000")
        with self.assertRaises(ValueError):
            truth._parse(ET.tostring(self.tree), self.fid)

    def test_reject_whole_frame(self):
        for node, key, value in (
            (self.group, "Amount", "1"), (self.tree.find("LabelInfo/MissedLabel"), "Amount", "1"),
            (self.group[1], "labelType", "NEG"), (self.group[1], "isVirtualScene", "true"),
            (self.group[1], "shape", "TRIANGLE"), (self.group[1], "fValue", "0"),
            (self.group[1], "ID", "0"), (self.group[1], "edgePts01Y", "1185"),
            (self.group[1], "edgePts00X", "40"), (self.group[0], "definition", "fuzzy"),
            (self.group[0], "edgePts01X", "46.49"), (self.group[0], "edgePts01Y", "60"),
            (self.group[0], "isCovered", "Level1"), (self.group[0], "fValue", "70")
        ):
            old = node.get(key)
            node.set(key, value)
            with self.subTest(key=key), self.assertRaises(ValueError):
                truth._parse(ET.tostring(self.tree), self.fid)
            node.set(key, old)
