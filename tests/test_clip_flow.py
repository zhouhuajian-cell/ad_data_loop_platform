import json
import zlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import clip_flow as flow


class ClipFlowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        patcher = patch.multiple(flow, ROOT=root / "state", SOURCE=root / "input")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.path = flow.SOURCE / "test" / "clips.json"
        self.path.parent.mkdir(parents=True)
        self.rows = [
            dict(
                clip_id="shared",
                video_id=video,
                frame_paths=[video + ".jpg"],
                decision="AUTO_PASS",
                vlm_result={"scene": {"time": ["夜晚", "夜晚"]}},
            )
            for video in ("one", "two")
        ]
        self.write()

    def write(self):
        self.path.write_text(json.dumps(self.rows), encoding="utf8")
        flow.sync()

    def seed_completed(self):
        # The production browser uses evidence facets, never legacy model guesses.
        with flow.db() as c:
            for uid,src in c.execute("SELECT id,src_hash FROM clips WHERE active=1").fetchall():
                c.execute("INSERT OR REPLACE INTO evidence_queue VALUES(?,0,'done','done',1,NULL)",(uid,))
                c.execute("INSERT OR REPLACE INTO evidence_records VALUES(?,?,?,?,?,?,?,?)",
                          (uid,"clip-evidence-v2",src,json.dumps({"time":["夜晚"]}),"{}",
                           zlib.compress(b'{"summary":{}}'),zlib.compress(b'{}'),1))
                c.execute("INSERT OR REPLACE INTO verified_facet VALUES(?,?,?,?)",(uid,"test","time","夜晚"))

    def test_identity_and_selection(self):
        self.assertEqual(flow.browse({"project":"test","dim":"time","val":"夜晚","scope":"verified"})["total"],0)
        self.seed_completed()
        d = flow.browse({"project": "test", "dim": "time", "val": "夜晚"})
        self.assertEqual(d["total"], 2)
        self.assertEqual(d["facets"][0]["n"], 2)
        x, y = d["items"]
        self.assertNotEqual(x["id"], y["id"])
        self.assertEqual(
            list(flow.candidates("test", [x["id"]], 1))[0]["path"], x["video"] + ".jpg"
        )
        with self.assertRaises(ValueError):
            list(flow.candidates("wrong", [x["id"]], 1))

    def test_review_and_resync(self):
        x, y = flow.browse({})["items"]
        flow.act(dict(action="REJECTED", ids=[x["id"]], note="复核"))
        self.rows[0]["decision"] = "APPROVED"
        self.rows[1]["decision"] = "APPROVED"
        self.write()
        self.assertEqual(flow.browse({"status": "REJECTED"})["items"][0]["id"], x["id"])
        self.assertEqual(flow.browse({"id": x["id"]})["history"][0]["note"], "复核")
        with self.assertRaises(ValueError):
            list(flow.candidates("test", [x["id"]], 1))
        with self.assertRaises(ValueError):
            list(flow.candidates("test", [y["id"]], 1))
        self.seed_completed()
        self.assertEqual(len(list(flow.candidates("test", [y["id"]], 1))), 1)

    def test_remove_and_reappear(self):
        x = flow.browse({})["items"][0]
        saved = self.rows
        self.rows = [item for item in saved if item["video_id"] != x["video"]]
        self.write()
        self.assertEqual(flow.browse({})["total"], 1)
        with self.assertRaises(ValueError):
            flow.browse({"id": x["id"]})
        self.rows = saved
        self.write()
        self.seed_completed()
        self.assertEqual(flow.browse({})["facets"][0]["n"], 2)

    def test_rollback(self):
        self.rows.append(self.rows[0])
        with self.assertRaises(ValueError):
            self.write()
        self.assertEqual(flow.browse({})["total"], 2)

    def test_queue_exclusion(self):
        uid = flow.browse({})["items"][0]["id"]
        with patch.object(flow, "ensure_worker"):
            flow.act(dict(action="judge", ids=[uid]))
            for action in ["judge", "APPROVED"]:
                with self.assertRaises(ValueError):
                    flow.act(dict(action=action, ids=[uid]))
        self.assertEqual(flow.browse({"job": "queued"})["total"], 1)
        with self.assertRaises(ValueError):
            list(flow.candidates("test", [uid], 1))


if __name__ == "__main__":
    unittest.main()
