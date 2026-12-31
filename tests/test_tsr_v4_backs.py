import copy
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tools")]
from tools import mining_bridge as bridge,task_provenance
import run_tsr_detect_pool as detector
import production_perception
import tsr_v4_backs as backs


class RearPool(unittest.TestCase):
    def setUp(self):
        scratch=TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.job=Path(scratch.name)/"job"
        self.job.mkdir()
        self.pools=self.job.parent/"pools"
        patcher=patch.object(bridge,"POOLS_DIR",str(self.pools))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.args=dict(job="job",country="RO",release="f"*64,folder=self.job)
        self.hit=dict(decision="back",fine_code="Other",box=[12,8,30,28],simulation_only=True,
                      score=.85,sign_policy=backs.VERSION)
        self.row=dict(width=120,height=80,path="/ro/source.jpg",sha256="a"*64,
                      hits=[dict(self.hit),dict(box=[52,9,77,31],decision="front",fine_code="Other")])

    def test_mixed_alias_dedup_and_publish(self):
        original=copy.deepcopy(self.row)
        alias=dict(self.row,path="/ro/b.jpg")
        alias["hits"]=[dict(self.hit,box=[12,8,29,27],score=.7),dict(box=[80,2,100,20],decision="review")]
        pool=backs.build_pool([self.row,alias],**self.args)
        self.assertEqual(self.row,original)
        self.assertEqual(pool,backs.build_pool([alias,self.row],**self.args))
        self.assertEqual(pool["frame_count"],1)
        self.assertEqual(pool["box_count"],1)
        self.assertFalse(pool["training_eligible"])
        self.assertNotIn("frames",pool)
        item=pool["items"][0]
        self.assertEqual(item["paths"],["/ro/b.jpg","/ro/source.jpg"])
        self.assertEqual(item["protected"],[[52,9,77,31],[80,2,100,20]])
        self.assertEqual(item["boxes"][0]["label"],"Other")
        self.assertEqual(item["boxes"][0]["source_path"],self.row["path"])
        path=backs.publish(pool,self.pools)
        self.assertEqual(path,backs.publish(pool,self.pools))
        path.write_bytes(b'{"manual":true}')
        with self.assertRaises(ValueError):
            backs.publish(pool,self.pools)
        self.assertEqual(path.read_bytes(),b'{"manual":true}')

    def test_manual_decisions_follow_box_not_order(self):
        items=[dict(box=[51,9,77,30]),dict(box=[11,8,30,29])]
        frame=dict(sha=self.row["sha256"],items=items)
        with sqlite3.connect(self.job/"tsr-human.sqlite3") as c:
            c.executescript("CREATE TABLE info(k,v); INSERT INTO info VALUES('job','job');"
                            "CREATE TABLE work(sha,data); CREATE TABLE votes(sha,idx,answer);")
            c.execute("INSERT INTO work VALUES(?,?)",(frame["sha"],json.dumps(frame)))
            c.execute("INSERT INTO votes VALUES(?,1,'front')",(frame["sha"],))
        c.close()
        self.assertEqual(backs.build_pool([self.row],**self.args)["count"],0)
        with sqlite3.connect(self.job/"tsr-human.sqlite3") as c:
            self.assertEqual(c.execute("SELECT answer FROM votes").fetchone()[0],"front")
            c.execute("UPDATE votes SET answer='back'")
        c.close()
        self.assertEqual(backs.build_pool([self.row],**self.args)["count"],1)
        (self.job/"excluded.json").write_text(json.dumps([frame["sha"]]))
        self.assertEqual(backs.build_pool([self.row],**self.args)["count"],0)

    def test_only_explicit_back_allowed(self):
        for change in (dict(manual_label="Other"),dict(human_answer="unsure"),dict(expanded=True),
                       dict(fine_code="max_speed"),dict(simulation_only=False),dict(decision="review")):
            row=dict(self.row,hits=[dict(self.hit,**change)])
            pool=backs.build_pool([row],**self.args)
            self.assertEqual(pool["count"],0)
            with self.assertRaises(ValueError):
                backs.publish(pool,self.pools)
        for change in (dict(country="BR"),dict(sign_policy="old"),dict(tsr_release="a"*64),
                       dict(box=[1,1,2,float("nan")]),dict(box=[3,5,6,200])):
            with self.assertRaises(ValueError):
                backs.build_pool([dict(self.row,hits=[dict(self.hit,**change)])],**self.args)

    def test_read_only_api_and_command_guards(self):
        pool=backs.build_pool([self.row],**self.args)
        key=pool["pool_id"]
        path=backs.publish(pool,self.pools)
        original=path.read_bytes()
        detail=bridge.get_clean_pool(key)["pool"]
        self.assertTrue(detail["read_only"])
        self.assertEqual(detail["sample_frames"][0]["boxes"][0]["engine"],"TSR")
        self.assertEqual(bridge.list_clean_pools()["pools"][0]["frame_count"],1)
        with patch("subprocess.Popen") as child:
            for operation in (bridge.delete_clean_pool,bridge.stop_clean_pool,bridge.start_tsr_detect_pool):
                self.assertFalse(operation(key)["ok"])
            child.assert_not_called()
        with patch.object(sys,"argv",["run_tsr_detect_pool.py","--manifest",str(path)]):
            with self.assertRaises(SystemExit):
                detector.main()
        with self.assertRaises(ValueError):
            detector.run_streaming_pipeline(path,pool,.35,1)
        self.assertEqual(path.read_bytes(),original)
        # Copying a preview into a task-shaped manifest cannot confer approval.
        fake=self.pools/"CLEAN_attempt.json"
        fake.write_text(json.dumps(dict(pool,state="done",frames=pool["items"])))
        with self.assertRaises(ValueError):
            task_provenance.load_pool_snapshot("CLEAN_attempt","TSR","RO")
        with self.assertRaises(ValueError):
            production_perception.cleaning_evidence(fake)

    def test_legacy_detection_and_preview_unchanged(self):
        self.pools.mkdir()
        frames=[dict(path="/legacy.jpg",boxes=[dict(label="traffic sign")])]
        (self.pools/"CLEAN_legacy.json").write_text(json.dumps(dict(pool_id="CLEAN_legacy",frames=frames)))
        self.assertEqual(bridge.get_clean_pool("CLEAN_legacy")["pool"]["sample_frames"],frames)
        with patch("subprocess.Popen") as child:
            self.assertTrue(bridge.start_tsr_detect_pool("CLEAN_legacy")["ok"])
            child.assert_called_once()
