import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import clip_flow as flow
import clip_refresh as refresh
from clip_quality import run, evaluate


class ClipQualityTest(unittest.TestCase):
    def test_refresh_is_atomic(self):
        uid="b"*64
        with tempfile.TemporaryDirectory() as root, patch.object(flow,"ROOT",Path(root)):
            flow.init()
            path=Path(root)/"image.jpg"
            path.write_bytes(b"test")
            with flow.db() as c:
                c.execute("INSERT INTO clips VALUES(?,'p','n','v',0,1,1,'REVIEW',1,'{}',1,'hash')",(uid,))
                c.execute("INSERT INTO detail VALUES(?,?)",(uid,flow.pack(dict(frame_paths=[str(path)]))))
                c.commit()
                self.assertEqual(refresh.schedule(c,[uid,uid]),1)
                self.assertEqual(refresh.schedule(c),0)
            frame=dict(index=0,objects=[],signs=[],readable=True,path=str(path),source_sha256="test",source_version=flow.quality.frame_version(path))
            detection=dict(policy=flow.quality.POLICY,frames=[frame],models={})
            summary=dict(confirmed={"time":["白天"]},pending={},proof={},frames=1,motion_candidates=[])
            self.assertTrue(refresh.stage(uid,"hash",detection,summary))
            with flow.db() as c:
                self.assertIsNone(flow.evidence_detail(c,uid))
                c.execute("UPDATE evidence_queue SET context_state='running'")
                payload=refresh.pending(c,uid,"hash")[0]
            ctx=dict(agreed={},candidate={},verified={},proof={},geometry=dict(proposals={"scene":["城市道路"]}))
            with patch.object(flow,"index_tags",side_effect=ValueError("index failed")):
                with self.assertRaises(ValueError):
                    refresh.publish(uid,"hash",payload,ctx)
            with flow.db() as c:
                self.assertIsNone(flow.evidence_detail(c,uid))
                self.assertEqual(c.execute("SELECT tags FROM clips").fetchone()[0],"{}")
            refresh.publish(uid,"hash",payload,ctx)
            with flow.db() as c:
                detail=flow.evidence_detail(c,uid)
                self.assertEqual(detail["context"]["geometry"]["proposals"]["scene"],["城市道路"])
                self.assertEqual(detail["confirmed"]["scene"],[])
                self.assertEqual(detail["pending"]["scene"],[])
                self.assertEqual(c.execute("SELECT dim FROM verified_facet").fetchone()[0],"time")
                self.assertEqual([tuple(r) for r in c.execute("SELECT dim,val FROM facet")],[("time","白天")])

    def test_invalid_timeline(self):
        for times in ([1,1],[2,1],[0,float("nan")],[1,3],[1]):
            with self.assertRaises(ValueError):
                flow.frame_times(dict(frame_paths=["a","b"],frame_timestamps=times,end_timestamp=2),"p")

    def test_votes(self):
        runs = [dict(model=m, scores={"weather": [dict(label="晴天", margin=.01)]*3})
                for m in ("a", "b")]
        result = flow.quality.quality({"objects":["小车"],"time":["白天"]},
                                     {"objects":["行人"],"time":["夜晚"]}, {}, {"runs":runs})
        self.assertEqual(len(result), 10)
        self.assertIn("static_obstacles",result)
        self.assertTrue(result["weather"]["dual"])
        self.assertEqual(result["weather"]["state"], "pending")
        self.assertEqual(result["time"]["state"], "conflict")
        self.assertEqual(result["objects"]["pending"], ["小车"])
        self.assertEqual(result["objects"]["state"], "verified")
        self.assertEqual(result["events"]["state"], "unknown")

    def test_replay(self):
        uid = "a"*64
        with tempfile.TemporaryDirectory() as root, patch.object(flow,"ROOT",Path(root)):
            flow.init()
            with flow.db() as c:
                c.execute("INSERT INTO snapshots VALUES('p','s',0)")
                c.execute("INSERT INTO clips VALUES(?,'p','n','v',0,1,2,'REVIEW',1,'{}',1,'hash')",(uid,))
            def scan():
                flow.write_evidence(uid,"hash",dict(policy="clip-evidence-v2",models={}),
                                    dict(confirmed={"time":["夜晚"]},pending={},frames=2,proof={},motion_candidates=[]))
            scan()
            with flow.db() as c:
                ev=flow.evidence_detail(c,uid)
                truth=dict(id=uid,revision=ev["revision"],blind=True,labels={"time":["白天"]})
                scores=evaluate(c,[truth])
                self.assertEqual(scores["time"],dict(samples=1,precision=0,recall=0))
                self.assertIsNone(scores["scene"]["recall"])
                with self.assertRaises(ValueError):
                    evaluate(c,[truth,truth])
            flow.verify_dimension(dict(ids=[uid],dim="time",values=[],frames=[0],note="no reliable time"))
            scan()
            with flow.db() as c:
                self.assertEqual(flow.evidence_detail(c,uid)["confirmed"]["time"],[])
                c.execute("DELETE FROM clip_quality")
                c.commit()
                self.assertEqual(run(c)["dimensions"]["time"]["manual"],1)
                self.assertEqual(run(c,True)["records"],1)
                self.assertEqual(run(c,True)["records"],0)
            self.assertEqual(flow.browse({"quality":"verified","dim":"time"})["total"],1)
            self.assertEqual(flow.browse({"all_dims":"1"})["quality"]["events"]["unknown"],1)
