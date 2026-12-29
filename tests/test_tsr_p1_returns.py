from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np

from tools import tsr_p1_returns as flow
from tools import tsr_p0_package as p
from tools import tsr_p1_truth_search as search


class Returns(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        src = self.root / "source.jpg"
        img = self.root / "changed.jpg"
        for i, path in enumerate((src, img)):
            path.write_bytes(cv2.imencode(".jpg", np.full((32, 40, 3), i*80, np.uint8))[1].tobytes())
        fid = self.fid = search.digest(src.read_bytes())
        meta = dict(frame_id=fid, width=40, height=32, camera="front", source_job="job",
                    timestamp_ms=1, path_sha256=search.digest(str(src).encode()))
        self.sources = {fid: dict(meta, path=str(src))}
        target = dict(target_id="a"*64, box=[1, 2, 9, 10], usable=True, score=.9, shape="circle")
        frame = dict(meta, sha256=fid, path=str(src), country="RO", model="private",
                     cut=.4, targets=[target])
        obj = {"target_id": target["target_id"], "class": "speed_limit_50",
               "source_bbox": target["box"], "bbox": [1, 2, 10, 11],
               "shape": "circle", "material": "secret"}
        record = dict(frame=frame, image=str(img), image_sha256=search.digest(img.read_bytes()),
                      objects=[dict(obj, semantic_verified=False)],
                      quality=dict(status="passed", passed=True, rc10m=True))
        self.pkg = p.build_package([record], self.root)
        img.unlink()
        entry = p.readback(self.pkg)["frames"][0]
        self.row = dict(meta, origin="human_original_tsr", complete=True, review_id="human",
                        objects=[dict(category="speed_limit_30", bbox=target["box"]),
                                 dict(category="warning_test", bbox=[20, 2, 30, 12])])
        self.review = dict(frame_id=fid, review_id="second", shapes=["round", "triangle"],
                           replacements=[obj], image_sha256=entry["image_sha256"],
                           json_sha256=entry["json_sha256"], truth_sha256=flow._hash(self.row))

    def process(self, name="out", approve=True):
        return flow.run([self.pkg], self.root/name, self.sources, [self.row],
                        {self.fid: flow._hash(self.row)}, [self.review],
                        {self.fid: flow._hash(self.review)} if approve else {})

    def test_task_isolation(self):
        out = self.root/"pending"
        self.assertEqual(flow.run([self.pkg], out, self.sources)["tasks"], 1)
        task = out/"tasks"
        self.assertEqual({x.name for x in task.iterdir()}, {"frames.json", self.fid+".image"})
        self.assertEqual(search.digest((task/(self.fid+".image")).read_bytes()), self.fid)
        self.assertEqual(set(search.read(task/"frames.json")[0]),
                         set(self.sources[self.fid])-{"path"})

    def test_formal(self):
        dest = self.root/"out"/"formal"/self.process()["formal"][0]
        self.assertTrue(p.readback(dest)["training_eligible"])
        labels = search.read(dest/(self.fid+".json"))["objects"]
        self.assertEqual([(x["class"], x["synthetic"]) for x in labels],
                         [("speed_limit_50", True), ("warning_test", False)])

    def test_fail_closed(self):
        self.assertFalse(self.process("unsigned", False)["formal"])
        self.review["image_sha256"] = self.fid
        self.assertFalse(self.process("wrong")["formal"])
        self.review["image_sha256"] = p.readback(self.pkg)["frames"][0]["image_sha256"]
        self.row["objects"][0]["bbox"] = [2, 2, 9, 10]
        self.review["truth_sha256"] = flow._hash(self.row)
        self.assertEqual(self.process("shift")["tasks"], 1)
        self.row["trusted"] = True
        self.assertFalse(self.process("self")["formal"])

    def test_source_and_duplicate(self):
        (self.root/"source.jpg").write_bytes(b"bad")
        result = self.process()
        self.assertEqual((result["tasks"], result["gaps"], result["formal"]), (0, 1, []))
        with self.assertRaises(ValueError):
            flow.run([self.pkg]*2, self.root/"dup", self.sources)

    def test_mixed_packages(self):
        rec = search.read(self.pkg/(self.fid+".json"))["record"]
        frame = rec["frame"]
        src = self.root/"second.jpg"
        src.write_bytes(cv2.imencode(".jpg", np.full((32, 40, 3), 90, np.uint8))[1].tobytes())
        key = search.digest(src.read_bytes())
        frame.update(frame_id=key, sha256=key, path=str(src))
        self.sources[key] = dict(self.sources[self.fid], frame_id=key, path=str(src),
                                 path_sha256=search.digest(str(src).encode()))
        img = self.root/"second-edit.jpg"
        img.write_bytes(cv2.imencode(".jpg", np.full((32, 40, 3), 120, np.uint8))[1].tobytes())
        rec.update(image=str(img), image_sha256=search.digest(img.read_bytes()))
        rec["objects"][0]["semantic_verified"] = True
        other = p.build_package([rec], self.root)
        result = flow.run([other, self.pkg], self.root/"mixed", self.sources,
                          [self.row], {self.fid: flow._hash(self.row)}, [self.review],
                          {self.fid: flow._hash(self.review)})
        self.assertEqual((result["tasks"], result["verified"], len(result["formal"])), (1, 1, 1))
