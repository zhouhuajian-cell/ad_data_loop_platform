import csv
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import clip_calibration as tc


class Calibration(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        rows=[dict(uid=str(i),project="RU",duration=4.9,source_hash="test",frames=["a","b","c"],
                   scene="back_truck",split="calibration") for i in range(50)]
        manifest=dict(rows=rows+[dict(rows[0],uid="holdout",split="test")])
        for k,v in [("MEMBERS",tc.digest(rows)),("FROZEN",tc.digest(manifest))]:
            p=patch.object(tc,k,v)
            p.start()
            self.addCleanup(p.stop)
        tc.install(manifest,self.root)
        with sqlite3.connect(self.root/"clips.db") as db:
            db.executescript("""create table clips(id,name,project,n,src_hash,active);
               create table evidence_records(id,source_hash,evidence);
               insert into clips values('0','zero','RU',3,'test',1);""")
            evidence=dict(detection=dict(frames=[dict(source_sha256=k) for k in rows[0]["frames"]]))
            db.execute("insert into evidence_records values('0','test',?)",(zlib.compress(json.dumps(evidence).encode()),))
        db.close()
        self.body=dict(uid="0",decision="yes",source_hash="test",start=0,end=2,revision=0,reviewer="reviewer")

    def test_progress_and_export(self):
        state=tc.handle(self.root,tc.BATCH)
        self.assertEqual((state["total"],state["done"]),(50,0))
        for i,(decision,done) in enumerate([("yes",1),("no",1),("skip",0),("withdraw",0)]):
            state=tc.handle(self.root,tc.BATCH,dict(self.body,decision=decision,revision=i))
            self.assertEqual(state["done"],done)
            with (self.root/"calibration"/tc.BATCH/"reviews.csv").open(encoding="utf-8-sig") as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),50)
            self.assertEqual(rows[0]["truth"],{"yes":"1","no":"0"}.get(decision,""))
            with self.assertRaises(ValueError):
                tc.handle(self.root,tc.BATCH,self.body)

    def test_bad_vote(self):
        for bad in [dict(uid="holdout"),dict(start=-1),dict(end=3),dict(reviewer=""),dict(source_hash="changed")]:
            with self.assertRaises(ValueError):
                tc.handle(self.root,tc.BATCH,dict(self.body,**bad))
        self.assertEqual(tc.handle(self.root,tc.BATCH)["done"],0)

    def test_independent_batch_isolated(self):
        rows=[dict(uid="t"+str(i),project="TH",duration=4.9,source_hash="different",
                   frames=["a","b","c"],scene="back_truck",split="test") for i in range(100)]
        m=dict(rows=rows)
        with patch.object(tc,"TEST_MEMBERS",tc.digest(rows)),patch.object(tc,"FROZEN",tc.digest(m)):
            tc.install(m,self.root,"truck100")
            self.assertEqual(tc.handle(self.root,"truck100")["total"],100)
            with self.assertRaises(ValueError):
                tc.handle(self.root,"truck100",self.body)
        self.assertEqual(tc.handle(self.root,tc.BATCH)["total"],50)
        with self.assertRaises(ValueError):
            tc.handle(self.root,"../truck100")

