import json
import sqlite3
from contextlib import closing
from test_frame_delete import TestFrameDelete as Base, screen, task_delete, unittest


class Corrections(unittest.TestCase):
    setUp = Base.setUp

    def fixture(self):
        self.state["config"]["tsr_route"] = {"sha256": "detector"}
        screen.dump(self.d / "status.json", self.state)
        token = "b"*64 + ":" + "c"*64
        binding = dict(job=self.key, version="v1", classes=list(range(35)),
                       detector="detector", review_only=True)
        box = [10, 20, 30, 40]
        with closing(sqlite3.connect(self.d/"fine35-2.sqlite3")) as db:
            db.executescript("create table metadata(name,value);create table predictions(id,result);")
            db.executemany("insert into metadata values(?,?)", [
                ("binding", json.dumps(binding)), ("progress", json.dumps(dict(completed=True)))])
            db.execute("insert into predictions values(?,?)",
                       (token, json.dumps([dict(fine_model="v1", fine_code="A", review_box=box)])))
            db.commit()
        self.path = self.d/"review-corrections-v1.json"
        self.doc = dict(job=self.key, version="v1", changes={token+":0":{"from":"A","box":box}})
        screen.dump(self.path, self.doc)

    def test_valid(self):
        self.fixture()
        self.assertTrue(task_delete.delete_task(self.key)["ok"])
        self.assertFalse(self.d.exists())

    def test_legacy(self):
        self.fixture()
        self.path.unlink()
        self.assertTrue(task_delete.delete_task(self.key)["ok"])

    def test_mismatches(self):
        self.fixture()
        token = next(iter(self.doc["changes"]))
        for diff in [dict(job="d"*32), dict(version="v2"), dict(changes=[]),
                     dict(changes={token:{"from":"B","box":[10,20,30,40]}}),
                     dict(changes={token:{"from":"A","box":[10,20,30,41]}}),
                     dict(changes={token[:-1]+"1":{}})]:
            screen.dump(self.path, dict(self.doc, **diff))
            with self.assertRaises(ValueError):
                task_delete.delete_task(self.key)
            self.assertTrue((self.d/"status.json").exists())

    def test_unbound(self):
        self.fixture()
        (self.d/"fine35-2.sqlite3").unlink()
        with self.assertRaises(ValueError):
            task_delete.delete_task(self.key)
