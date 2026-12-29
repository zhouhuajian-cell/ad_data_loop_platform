import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from tools import tsr_p1_truth_search as ts


class TruthSearch(unittest.TestCase):
    def setUp(self):
        self.key = "a" * 64
        self.frame = dict(frame_id=self.key, timestamp_ms=1234567890123, camera="cam_test",
                          source_job=ts.JOB, width=20, height=15, path_sha256="b" * 64)
        self.frames = {self.key: self.frame}
        self.row = dict(self.frame, origin="human_original_tsr", complete=True,
                        objects=[dict(category="test", bbox=[0, 1, 20, 15])], review_id="test")

    def approved(self):
        return {self.key: ts.digest(json.dumps(self.row, sort_keys=True,
                                               separators=(",", ":")).encode())}

    def test_pending_only(self):
        self.assertEqual(ts.validate([self.row], self.frames, self.approved()), 1)
        self.row["objects"] = []
        self.assertEqual(ts.validate([self.row], self.frames, self.approved()), 1)

    def test_binding(self):
        for rows, frames, approval in [([self.row]*2, self.frames, self.approved()),
                                       ([self.row], {}, self.approved()),
                                       ([self.row], self.frames, {})]:
            with self.assertRaises(ValueError):
                ts.validate(rows, frames, approval)

    def test_bad_data_even_when_approved(self):
        for changes in [dict(camera="other"), dict(timestamp_ms=0), dict(complete=1),
                        dict(origin="model"), dict(origin="simulation"), dict(origin="prelabel"),
                        dict(objects=self.row["objects"] * 2), dict(trusted=True),
                        dict(objects=[dict(category="x", bbox=[True, 1, 20, 15])]),
                        dict(objects=[dict(category="x", bbox=[0, 1, 21, 15])])]:
            old = self.row
            self.row = dict(old, **changes)
            with self.assertRaises(ValueError):
                ts.validate([self.row], self.frames, self.approved())
            self.row = old

    def test_search_leads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task = root / "frame_screen" / ts.JOB
            task.mkdir(parents=True)
            (task / "rows.json").write_text("[]")
            (root / "clip_flow").mkdir()
            db = sqlite3.connect(str(root / "clip_flow/clips.db"))
            db.execute("create table clips(name,video,active)")
            db.execute("insert into clips values ('foo','done_data/test',1)")
            db.commit()
            db.close()
            (root / "test_overseas_tsr_DE").mkdir()
            for run in ("a", "b"):
                d = root / run
                d.mkdir()
                (d / "sources.json").write_text(json.dumps({
                    self.key: dict(path="prelabel/1234567890.123.jpg"),
                    "c"*64: dict(path="1234567890.123.jpg")}))
            copies = d / "copies.jsonl"
            copies.write_text(json.dumps(["1234567890.123.xml", "0"*64, "d"*64]))
            result, hits = ts.search(self.frames, {"d"*64}, root, root, root)
            self.assertEqual(result["counts"]["index_rows"], 2)
            self.assertEqual(hits["timestamp_ms"], {self.key})
            self.assertFalse(hits["image_sha256"])
            copies.write_text(json.dumps(["other.xml", "0"*64, self.key]))
            self.assertEqual(ts.search(self.frames, set(), root, root, root)[1]["image_sha256"],
                             {self.key})


    def test_candidate_suppression_and_path_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            task = root / "frame_screen" / ts.JOB
            trace = root / "RO-890de4a3"
            scan = root / "scan"
            for d in (task, trace, scan):
                d.mkdir(parents=True)
            ids = ["%064x" % i for i in range(1948)]
            blocked = ids[:60] + ["%064x" % i for i in range(2000, 2540)]
            paths = ["cam_fake/%d_1234567890123_0_0.jpg" % i for i in range(24715)]
            rows = [dict(index=i, sha256=k, path=paths[i], job=ts.JOB,
                         state="candidate", width=10, height=20) for i, k in enumerate(ids)]
            rows[0].pop("path")
            source = root / "sources.json"
            for p, data in [(source, paths), (task / "status.json", dict(id=ts.JOB)),
                            (root / "suppress-samples.json", blocked),
                            (trace / "frame-trace.json", [dict(frame_id=k) for k in ids]),
                            (scan / "part-1.json", rows), (task / "rows.json", rows)]:
                p.write_text(json.dumps(data))
            frames, _ = ts.candidates(root, root, source)
            self.assertEqual(set(frames), set(ids[60:]))
            paths[100] = "other"
            source.write_text(json.dumps(paths))
            with self.assertRaises(ValueError):
                ts.candidates(root, root, source)
