import hashlib
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from tools.tsr_p1_compare import GEOMETRY, compare


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


class Comparison(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        parent = Path(temp.name)
        self.old, self.root = parent / "old", parent / "new"
        trace, selection, entries, files = [], {}, [], {}
        for folder, outcomes in ((self.old, [None, None, None, 0, 0]),
                                 (self.root, [0, 1, None, None, 0, 0])):
            current = folder == self.root
            folder.mkdir()
            with closing(sqlite3.connect(str(folder / "queue.db"))) as db:
                db.execute("CREATE TABLE items(job,fid,seq,frame,state,result)")
                for i, winner in enumerate(outcomes):
                    if current and i == 2:
                        continue
                    fid = "%064x" % i
                    targets = [dict(target_id=str(i)+str(j), usable=current or j == 0,
                                    score=.93, shape="circle" if current else "square")
                               for j in range(2)]
                    frame = dict(frame_id=fid, targets=targets)
                    passed = winner is not None
                    reason = "ok" if passed else ("hold" if current else GEOMETRY)
                    last = dict(passed=passed, mode="legacy")
                    result = dict(frame_id=fid, attempts=[last], reason=reason, batch_id=i//3+1,
                                  status="passed" if passed else "failed")
                    if passed:
                        obj = dict(target_id=targets[winner]["target_id"], material="a.png",
                                   shape=targets[winner]["shape"], rc10m_check=dict(confidence=.95))
                        last["objects"] = [obj]
                        rec = dict(frame=frame, objects=[obj], image_sha256=fid)
                        result["record"] = rec
                        if current and i != 4:
                            ann = dict(record=rec, objects=[dict(obj, synthetic=True)])
                            files[fid+".json"] = encode(ann)
                            entries.append(dict(frame_id=fid, image_sha256=fid,
                                                object_count=1, json_sha256=digest(ann)))
                    db.execute("INSERT INTO items VALUES (?,?,?,?,?,?)",
                               (folder.name, fid, i, encode(frame), "done", encode(result)))
                    if current:
                        selection[fid] = dict(stage="candidate" if i < 5 else "shape",
                                              p0_reason=trace[i]["final"] if i < 5 else "shape",
                                              targets={t["target_id"]: dict(orig="square",
                                                       track=dict(track_id="common")) for t in targets})
                    else:
                        trace.append(dict(frame_id=fid, final=reason, status=result["status"],
                                          ledger_sha256=digest(result)))
                db.commit()
            (folder/"job.json").write_bytes(encode(dict(job_id=folder.name, source_job="x",
                                                       valid=100, candidates=5, country="RO")))
        (self.old/"frame-trace.json").write_bytes(encode(trace))
        (self.root/"selection.json").write_bytes(encode(selection))
        manifest = dict(country="RO", mode="prelabel", frames=entries, frame_count=3, object_count=3)
        self.package = parent / digest(manifest)
        self.package.mkdir()
        files["manifest.json"] = encode(manifest)
        for name, data in files.items():
            (self.package/name).write_bytes(data)

    def test_counts(self):
        report = compare(self.root, self.package, self.old)
        self.assertEqual(report["geometry_inputs"], 3)
        self.assertEqual(report["geometry_unselected"], 1)
        self.assertEqual(report["passed"]["net_frames"], 2)
        self.assertEqual(report["excluded_after_pass"]["frames"], 1)
        final = report["package"]
        self.assertEqual(final["geometry_same"]["frames"], 1)
        self.assertEqual(final["geometry_other_only"]["frames"], 1)
        self.assertEqual(final["lost"], 2)
        self.assertEqual(final["net_per_1000"], 10)
        self.assertEqual(final["total"]["extra_edits"], 2)
        self.assertEqual(final["total"]["transitions"], {"square->circle": 3})
        self.assertEqual(final["total"]["hhi"], 1)
        self.assertEqual(final["total"]["fit"]["missing"], 3)
        self.assertEqual(report["sources"]["shape"]["packaged"], 1)
        self.assertEqual(report["batches"][2]["packaged"], 1)

    def test_tampered_annotation(self):
        (self.package/("0"*64+".json")).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "digest"):
            compare(self.root, self.package, self.old)

    def test_incomplete_queue(self):
        with closing(sqlite3.connect(str(self.root/"queue.db"))) as db:
            db.execute("UPDATE items SET state='running' WHERE seq=1")
            db.commit()
        with self.assertRaisesRegex(ValueError, "unfinished"):
            compare(self.root, self.package, self.old)

    def test_trace_drift(self):
        path = self.old/"frame-trace.json"
        trace = json.loads(path.read_bytes())
        trace[0]["final"] = "ok"
        path.write_bytes(encode(trace))
        with self.assertRaisesRegex(ValueError, "trace drift"):
            compare(self.root, self.package, self.old)
