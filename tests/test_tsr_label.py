from pathlib import Path
import sys
import unittest
import tempfile
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/p) for p in ("dashboard","tools")]
import tsr_label as label
from tsr_face_review import key


class QuickLabel(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        rows=[dict(path="a",sha256=str(i)*64,width=100,height=100,hits=[
            dict(box=[x,0,x+20,20],fine_code="0",fine_score=.7) for x in [10,40]]) for i in (1,2)]
        label.prepare(self.d,rows,{str(i):str(i) for i in range(35)},
                      {"groups":{key(r):["front","back"] for r in rows}})

    def call(self,n,op="next",**kw):
        return label.command(self.d,dict(session=str(n)*32,actor="worker",op=op,**kw))

    def test_claim_save_undo(self):
        with ThreadPoolExecutor(2) as pool:
            a,b=[r["frame"] for r in pool.map(self.call,[1,2])]
        self.assertNotEqual(a["sha"],b["sha"])
        self.assertIsNone(self.call(3)["frame"])
        save=dict(sha=a["sha"],rev=0,edits=[dict(index=0,answer="front",code="2"),dict(index=1,answer="back")])
        with self.assertRaises(ValueError):
            self.call(2,"save",**save)
        self.assertEqual(self.call(1,"save",**save)["progress"]["done"],1)
        with self.assertRaises(ValueError):
            self.call(1,"save",**save)
        a=self.call(1,"undo")["frame"]
        self.assertEqual(a["votes"],{})
        self.assertEqual(a["rev"],2)
        save.update(rev=2,edits=[dict(index=0,answer="reject"),dict(index=1,answer="unsure",code="1")])
        with self.assertRaises(ValueError):
            self.call(1,"save",**save)
        self.assertEqual(self.call(1)["progress"]["reviewed"],0)

    def test_return_and_expiry(self):
        a=self.call(1)["frame"]
        self.call(1,"save",sha=a["sha"],rev=0,edits=[dict(index=1,answer="unsure")])
        self.call(1,"leave")
        self.assertEqual(self.call(2)["frame"]["votes"][1]["answer"],"unsure")
        with patch.object(label.time,"time",return_value=9999999999):
            self.assertEqual(self.call(3)["frame"]["sha"],a["sha"])
            self.assertFalse(self.call(2,"renew",sha=a["sha"])["renewed"])
            self.assertNotEqual(self.call(3,"save",sha=a["sha"],rev=1,
                edits=[dict(index=0,answer="reject")])["frame"]["sha"],a["sha"])
