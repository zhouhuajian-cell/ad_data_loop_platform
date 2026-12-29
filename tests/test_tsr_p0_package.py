import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

import cv2
import numpy as np

from tools.tsr_p0_package import build_package, readback


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


class Delivery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "out"
        self.truth = {}
        self.rec = self.sample(10)

    def sample(self, n):
        def put(value):
            data = cv2.imencode(".jpg", np.full((24, 48, 3), value, np.uint8))[1].tobytes()
            path = self.root / str(value)
            path.write_bytes(data)
            return str(path), sha(data)

        path, fid = put(n)
        image, digest = put(n + 1)
        frame = dict(frame_id=fid, sha256=fid, path=path, country="RO", camera="front",
                     timestamp_ms=0, width=48, height=24, source_job="job", model="m",
                     cut=0.3, targets=[])
        old = []
        objects = []
        for x in (1, 15, 30):
            box = [x, 2, x + 9, 12]
            old.append({"class": "speed_limit_30", "bbox": box, "shape": "circle"})
            if x == 30:
                continue
            tid = sha((fid + str(x)).encode())
            frame["targets"].append(dict(target_id=tid, box=box, score=.8,
                                         usable=True, shape="circle"))
            objects.append({"class": "speed_limit_50", "source_bbox": box,
                            "bbox": [x, 2, x + 10, 13], "target_id": tid,
                            "material": "a", "shape": "circle", "semantic_verified": True})
        self.truth[fid] = dict(trusted=True, complete=True, source="fixture",
                               sha256=fid, objects=old)
        return dict(frame=frame, image=image, image_sha256=digest, objects=objects,
                    quality=dict(status="passed", passed=True, rc10m=True))

    def test_preview_prelabel(self):
        for mode in ("preview", "prelabel"):
            path = build_package([self.rec], self.out, mode, self.truth)
            m = readback(path)
            self.assertEqual(m["object_count"], 2)
            self.assertEqual(m["label_status"], "synthetic_only")
            self.assertFalse(m["training_eligible"])
            with self.assertRaises(FileExistsError):
                build_package([self.rec], self.out, mode)
            self.assertEqual(readback(path), m)

    def test_formal_offline(self):
        path = build_package([self.rec], self.out, "formal", self.truth)
        Path(self.rec["frame"]["path"]).unlink()
        Path(self.rec["image"]).unlink()
        m = readback(path)
        self.assertTrue(m["training_eligible"])
        self.assertFalse(m["sensor_fusion_eligible"])
        nodes = ET.parse(next(path.glob("*.xml"))).findall("LabelInfo/TrafficSign/Object")
        self.assertEqual([n.get("fValue") for n in nodes], ["50", "50", "30"])
        self.assertEqual(nodes[-1].get("isVirtualScene"), "false")
        self.assertEqual(nodes[-1].get("edgePts00X"), "30.00")

    def test_formal_blockers(self):
        fid = self.rec["frame"]["frame_id"]
        base = self.truth[fid]
        old = base["objects"]
        for patch in (dict(complete=False), dict(trusted=1), dict(sha256="0"*64),
                      dict(objects=old[1:]), dict(objects=old + old)):
            with self.assertRaises(ValueError):
                build_package([self.rec], self.out, "formal", {fid: dict(base, **patch)})
        with self.assertRaises(ValueError):
            build_package([self.rec], self.out, "formal")
        second = self.sample(40)
        second["frame"]["camera"] = "left"
        with self.assertRaises(ValueError):
            build_package([self.rec, second], self.out, "formal", self.truth)
        self.rec["objects"][1]["semantic_verified"] = False
        with self.assertRaises(ValueError):
            build_package([self.rec], self.out, "formal", self.truth)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_invalid_records(self):
        with self.assertRaises(ValueError):
            build_package([], self.out)
        for key, value in (("objects", []), ("objects", self.rec["objects"] * 2),
                           ("image_sha256", "1"*64),
                           ("quality", dict(status="passed", passed=True, rc10m=1))):
            with self.assertRaises(ValueError):
                build_package([dict(self.rec, **{key: value})], self.out)
        bad = copy.deepcopy(self.rec)
        bad["objects"][1]["bbox"][2] = 49
        with self.assertRaises(ValueError):
            build_package([bad], self.out)
        png = cv2.imencode(".png", np.zeros((24, 48), np.uint8))[1].tobytes()
        Path(self.rec["image"]).write_bytes(png)
        with self.assertRaises(ValueError):
            build_package([dict(self.rec, image_sha256=sha(png))], self.out)
        Path(self.rec["frame"]["path"]).write_bytes(png)
        with self.assertRaisesRegex(ValueError, "source digest"):
            build_package([self.rec], self.out)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_tamper_second_frame(self):
        second = self.sample(40)
        for ext in ("xml", "json", "jpg", "manifest"):
            path = build_package([self.rec, second], self.out / ext)
            manifest = path / "manifest.json"
            m = readback(path)
            row = m["frames"][1]
            if ext == "manifest":
                manifest.write_bytes(b"{}")
            else:
                file = path / (row["frame_id"] + "." + ext)
                if ext == "json":
                    ann = json.loads(file.read_bytes())
                    ann["objects"][1]["bbox"][0] += 1
                    data = dump(ann)
                elif ext == "xml":
                    data = file.read_bytes().replace(b"15.00", b"16.00")
                else:
                    data = b"invalid"
                file.write_bytes(data)
                row[("image" if ext == "jpg" else ext) + "_sha256"] = sha(data)
                manifest.write_bytes(dump(m))
                dest = path.parent / sha(manifest.read_bytes())
                path.rename(dest)
                path = dest
            with self.assertRaises(ValueError):
                readback(path)
