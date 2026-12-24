"""Scene jobs continue independently of the page that submitted them."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import sqlite3
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import scene_jobs as jobs
import scene_language as language


class Jobs(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        db=sqlite3.connect(self.root/"clips.db")
        db.execute("create table clips(project,active)")
        db.executemany("insert into clips values ('p',1)",[()]*30)
        db.commit()
        db.close()
        self.spec=dict(project="p",query="行人",mode="evidence",continuous=False)
        with patch.object(jobs.subprocess,"Popen"):
            self.uid=jobs.handle(self.root,dict(self.spec,job_action="start"))["task"]["id"]

    def call(self,action,**kwargs):
        return jobs.handle(self.root,dict(job_action=action,job=self.uid,**kwargs))

    def data(self,start,end,cursor):
        return dict(plan=language.plan_scene("行人"),plan_id="plan",mode="evidence",label="x",
                    review_only=True,model=None,coverage=dict(visited=end-start),warnings=[],
                    items=[dict(uid=str(i),training_eligible=False) for i in range(start,end)],
                    next=cursor)

    def run_worker(self,batch):
        with jobs.transaction(self.root) as db:
            token=jobs.lookup(db,self.uid)["token"]
        with patch("perception_engine.search_page",return_value=batch) as search:
            jobs.run(self.root,self.uid,token)
        return search

    def test_resume_pages_and_no_duplicate_launch(self):
        with self.assertRaises(ValueError):
            self.call("resume")
        self.run_worker(self.data(0,25,"cursor"))
        self.assertEqual(self.call("list")["tasks"][0]["state"],"paused")
        with patch.object(jobs.subprocess,"Popen"):
            self.call("resume")
        search=self.run_worker(self.data(25,30,""))
        self.assertEqual(search.call_args.args[1]["cursor"],"cursor")
        self.assertEqual(len(self.call("detail")["items"]),24)
        r=self.call("detail",page=2)
        self.assertEqual((r["task"]["found"],r["task"]["visited"],r["task"]["state"]),(30,30,"done"))
        self.assertEqual(len(r["items"]),6)
        with self.assertRaises(ValueError):
            self.call("resume")

    def test_reject_unreviewed_output_and_wrong_version(self):
        for change in [dict(review_only=False),dict(plan=dict(plan_id="wrong")),
                       dict(items=[dict(uid="x",training_eligible=True)])]:
            with self.assertRaises(ValueError):
                self.run_worker(dict(self.data(0,1,""),**change))
            self.assertEqual(self.call("detail")["items"],[])
            with jobs.transaction(self.root) as db:
                db.execute("UPDATE jobs SET state='queued'")

    def test_cooperative_pause(self):
        self.call("pause")
        search=self.run_worker(self.data(0,1,""))
        search.assert_not_called()
        self.assertEqual(self.call("detail")["task"]["state"],"paused")
        with self.assertRaises(ValueError):
            self.call("detail",page=-1)
