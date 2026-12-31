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

    def test_shadow_rows_are_not_counted_and_delete_with_job(self):
        import json
        import perception_fusion
        env={"PERCEPTION_FUSION_MODE":"shadow","SCENE_HUB_SHA256":"1"*64}
        with patch.dict("os.environ",env),patch.object(jobs.subprocess,"Popen"):
            self.uid=jobs.handle(self.root,dict(self.spec,job_action="start",mode="auto"))["task"]["id"]
            pin=perception_fusion.contract()
            batch=dict(self.data(0,1,""),fusion_pin=pin,fusion_shadow=[
                dict(uid="other",version=pin["version"],training_eligible=False,review_only=True)])
            call=self.run_worker(batch)
            self.assertEqual(call.call_args.args[1]["fusion_pin"],pin)
            with jobs.transaction(self.root) as db:
                job=jobs.lookup(db,self.uid)
                self.assertEqual(job["found"],1)
                self.assertEqual(json.loads(job["spec"])["shared_fusion"],pin)
                self.assertEqual(db.execute("select uid from fusion_shadow where job=?",(self.uid,)).fetchone()[0],"other")
                self.assertEqual(db.execute("select uid from hits where job=?",(self.uid,)).fetchone()[0],"0")
            self.call("delete")
            with jobs.transaction(self.root) as db:
                self.assertIsNone(db.execute("select uid from fusion_shadow where job=?",(self.uid,)).fetchone())

    def test_changed_plan_stops_before_inference(self):
        with jobs.transaction(self.root) as db:
            token=jobs.lookup(db,self.uid)["token"]
        with patch("perception_engine.plan_scene",return_value={"plan_id":"changed"}), \
                patch("perception_engine.search_page") as search, self.assertRaises(ValueError):
            jobs.run(self.root,self.uid,token)
        search.assert_not_called()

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

    def test_pause_while_indexing_and_resume(self):
        with jobs.transaction(self.root) as db:
            db.execute("UPDATE jobs SET total=0,spec=json_set(spec,'$.path','/mnt/test')")
        def indexing(path,progress,**options):
            self.call("pause")
            progress(1,1)
        with patch("scene_source.prepare",side_effect=indexing):
            self.run_worker(self.data(0,1,"")).assert_not_called()
        self.assertEqual(self.call("detail")["task"]["state"],"paused")
        with patch.object(jobs.subprocess,"Popen"):
            self.call("resume")
        with patch("scene_source.prepare",return_value=("p",1,1,0)) as rebuild:
            self.run_worker(self.data(0,1,""))
        rebuild.assert_called_once()
        self.assertEqual(self.call("detail")["task"]["visited"],1)

    def test_queue_order_cancel_resume_and_failure_isolation(self):
        with patch.object(jobs.subprocess,"Popen"):
            second,third,fourth=[self.call("start",**self.spec)["task"]["id"] for _ in range(3)]
            self.assertEqual([t["queue_position"] for t in self.call("list")["tasks"]],[4,3,2,1])
            self.call("pause")
            self.call("delete",jobs=[third])
            self.assertEqual(self.call("resume")["task"]["queue_position"],3)
        with patch("mining_queue.memory_wait",return_value=""), patch("perception_engine.search_page",side_effect=[
                ValueError("bad input"),self.data(0,2,""),self.data(0,3,"")]):
            jobs.drain(self.root,(self.root/"lock").open("a"))
        by_id={t["id"]:t for t in self.call("list")["tasks"]}
        self.assertNotIn(third,by_id)
        self.assertEqual(by_id[second]["state"],"failed")
        self.assertEqual((by_id[fourth]["found"],by_id[self.uid]["found"]),(2,3))

    def test_invalid_multi_path_is_atomic(self):
        with self.assertRaises(ValueError):
            self.call("start",paths=["/etc/passwd","/mnt/missing"],**self.spec)
        self.assertEqual(len(self.call("list")["tasks"]),1)

    def quota(self,n,basis="candidates"):
        with patch.object(jobs.subprocess,"Popen"):
            self.uid=jobs.handle(self.root,dict(self.spec,job_action="start",goal=n,basis=basis))["task"]["id"]

    def test_goal_phrase_and_conflict(self):
        self.assertEqual(jobs.goal_query({"query":"给我找500个减速带场景"}),("减速带场景",500,"candidates"))
        self.assertEqual(jobs.goal_query({"query":"至少两辆货车"})[1],0)
        with self.assertRaises(ValueError):
            jobs.goal_query({"query":"找500段减速带", "goal":20})

    def test_500_not_stopped_at_100(self):
        self.quota(500)
        with jobs.transaction(self.root) as db:
            for i in range(5):
                state=jobs.save_batch(db,jobs.lookup(db,self.uid),self.data(100*i,100*(i+1),str(i+1)),0,False)
                self.assertEqual(state,"running" if i<4 else "done")
        task=self.call("detail")["task"]
        self.assertTrue(task["goal_met"])
        self.assertEqual((task["reason"],task["counted"]),("goal",500))

    def test_exhaustion_and_duplicate(self):
        self.quota(5)
        data=self.data(0,4,"")
        for item in data["items"][:2]:
            item["match_sha"]="same"
        data["items"][2]["vote"]="reject"
        data["items"][3]["focus"]={"grade":"uncertain"}
        self.run_worker(data)
        task=self.call("detail")["task"]
        self.assertEqual((task["reason"],task["found"],task["remaining"]),("exhausted",3,4))

    def test_refill_on_reject(self):
        # Keep the refill isolated from the unrelated setup job.
        self.call("delete",jobs=[self.uid])
        self.quota(1)
        data=self.data(0,1,"next")
        data["items"][0]["evidence_revision"]="r"
        self.run_worker(data)
        with patch.object(jobs.subprocess,"Popen") as launch:
            jobs.record_review(self.root,self.uid,"0",dict(label="x",decision="no",evidence_revision="r"),1)
            launch.assert_called_once()
        request=self.run_worker(self.data(1,2,"z"))
        self.assertEqual(request.call_args.args[1]["cursor"],"next")
        self.assertEqual(self.call("detail")["task"]["rejected"],1)
        self.assertTrue(self.call("detail")["task"]["goal_met"])

    def test_confirmation_goal_counts_only_humans(self):
        self.quota(1,"confirmed")
        data=self.data(0,1,"")
        data["items"][0].update(evidence_revision="r",vote="support")
        self.run_worker(data)
        self.assertFalse(self.call("detail")["task"]["goal_met"])
        jobs.record_review(self.root,self.uid,"0",dict(label="x",decision="yes",evidence_revision="r"),1)
        self.assertTrue(self.call("detail")["task"]["goal_met"])
