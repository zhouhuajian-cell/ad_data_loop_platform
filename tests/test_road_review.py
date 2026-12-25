import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"dashboard"))
import road_review as review


class FrozenBoxes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        p=patch.object(review,"ROOT",root)
        p.start()
        self.addCleanup(p.stop)
        (root/"frames").mkdir()
        raw=b"sample"
        sha=hashlib.sha256(raw).hexdigest()
        (root/"frames"/(sha+".jpg")).write_bytes(raw)
        empty={k:[] for k in review.CLASSES}
        self.box=[.2,.2,.5,.5]
        item=dict(sha256=sha,width=1920,height=1080,split="independent",
                  baseline={**empty,"锥桶":[self.box,self.box]},candidate={**empty,"锥桶":[self.box]})
        blob=json.dumps(dict(labels=review.CLASSES,items=[item])).encode()
        (root/"manifest.json").write_bytes(blob)
        seal=hashlib.sha256(blob).hexdigest()
        (root/"manifest.sha256").write_text(seal)
        self.body=dict(sha256=sha,seal=seal,action="learn_boxes",label="锥桶",complete=True,
                       boxes=[self.box],decision="save",absent=False,revision=0)

    def submit(self,**kw):
        return review.review("independent",1,dict(self.body,**kw))

    def test_hidden_and_paired(self):
        view=review.review("independent",1)
        self.assertNotIn("baseline",json.dumps(view))
        self.assertIsNone(view["metrics"])
        self.assertEqual(self.submit()["rows"][0]["marked"],1)
        with self.assertRaises(ValueError):self.submit()
        with self.assertRaises(ValueError):self.submit(decision="all_absent",boxes=[],absent=True)
        for label in review.CLASSES[1:]:
            view=self.submit(label=label,boxes=[],decision="absent",absent=True)
        self.assertEqual(len(view["metrics"]),6)
        frame,box=view["metrics"][:2]
        self.assertEqual(frame["baseline"]["p"],1.)
        self.assertEqual(box["baseline"]["p"],.5)
        self.assertEqual(box["candidate"]["p"],1.)
        rev=view["rows"][0]["box_feedback"]["锥桶"]["revision"]
        self.assertIsNone(self.submit(decision="withdraw",boxes=[],revision=rev)["metrics"])

    def test_prediction_view_is_not_a_vote(self):
        result=review.review("results",1,category="锥桶")
        item=result["rows"][0]
        self.assertEqual(item["predictions"]["锥桶"],[self.box])
        self.assertEqual(result["progress"]["independent"]["done"],0)
        self.assertNotIn("predictions",review.review("independent",1)["rows"][0])
        accept=dict(self.body,decision="accept_predictions",boxes=[])
        with self.assertRaises(ValueError):review.review("independent",1,accept)
        self.submit(decision="absent",absent=True,boxes=[])
        result=review.review("results",1,accept)
        self.assertEqual(result["rows"][0]["marked"],3)
        self.assertEqual(result["rows"][0]["box_feedback"]["锥桶"]["boxes"],[])
        self.assertTrue(review.review("independent",1)["assisted"])
        self.assertIsNone(result["metrics"])
        with self.assertRaises(ValueError):review.review("results",1,accept)

    def test_frame_only_review_does_not_invent_boxes(self):
        body=dict(self.body,decision="accept_frame",boxes=[])
        review.review("results",1,body)
        view=review.review("independent",1)
        self.assertEqual(len(view["metrics"]),3)
        self.assertTrue(all(m["unit"]=="frame" for m in view["metrics"]))
        self.assertEqual(view["metrics"][0]["candidate"]["tp"],1)
        vote=view["rows"][0]["box_feedback"]["锥桶"]
        self.assertTrue(vote["present"])
        self.assertIsNone(vote["boxes"])
        view=self.submit(decision="without_target",boxes=[],revision=vote["revision"])
        self.assertEqual(view["metrics"][0]["candidate"]["fp"],1)
        self.assertTrue(view["assisted"])

    def test_reject_invalid_and_cross_batch(self):
        for kw in [dict(label="小车"),dict(complete=False),dict(seal="wrong"),dict(boxes=[]),
                   dict(boxes=[self.box]*2),dict(sha256="bad"),dict(boxes=[[0,0,1.2,1]])]:
            with self.assertRaises(ValueError):self.submit(**kw)
        with self.assertRaises(ValueError):review.review("training",1,self.body)
        view=self.submit(decision="all_absent",boxes=[],absent=True)
        self.assertEqual(view["progress"]["independent"]["done"],1)
        self.assertEqual(view["metrics"][0]["status"],"样本不足")
        self.assertFalse((review.ROOT/"learning.sqlite3").exists())
