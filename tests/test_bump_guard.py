import copy
from pathlib import Path
import sys
import tempfile
import unittest
import os
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"dashboard"))
import bump_guard as g
import bump_watch as watch
import bump_release as release


class GuardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root/("f"*32)
        self.profile = {k:k+"-test" for k in g.FIELDS}
        self.profile["root"]=str(self.root)
        self.report={str(n):dict(total=n,pending=0,passed=True,lost_confirmed=[],
                                  candidate=dict(tp=t,fn=0,fp=0,precision=1.,recall=1.))
                     for n,t in ((74,65),(97,41),(210,1))}
        self.binding=dict(release=dict(build=self.profile["build"]),files=dict.fromkeys(self.report,"digest"))
        lock = {k:self.profile[v] for k,v in g.LOCK.items()}
        lock.update(bump_resize=[384,384,3],expand=True,fusion_preview=True,road_evidence=True,
                    inference_service="ipc")
        cfg = dict(lock,mode="object",labels=["减速带"],reuse_tags=True,directory="media",
                   group="224ca8bb1b3342c0a64c90c6752428e6",source_format="MP4",
                   perception_release=self.binding["release"],bump_lock=lock)
        self.job = dict(id=self.folder.name,config=cfg,scanned=12,matched=1,unreadable=0,
                        published=1,state="running",pid=42,schedule_stats=dict(
                            frames=12,router_frames=12,router_windows=144,bump_windows=20,bump_encoder_batches=1))
        g.save(self.folder/"config.json",cfg)
        self.hit = dict(label="减速带",scale="local-rubber",bump_head=self.profile["head"],bump_margin=.4)
        g.save(self.folder/"rows.json",[dict(hits=[self.hit])])

    def test_no_missing_partial_or_inferior_regression(self):
        for key in self.report:
            bad=copy.deepcopy(self.report)
            bad[key]["candidate"]["fp"]=1
            with self.assertRaises(ValueError):
                release.seal(self.profile,bad,self.binding)
        del self.report["210"]
        with self.assertRaises(ValueError):
            release.seal(self.profile,self.report,self.binding)
        with self.assertRaises(ValueError):
            g.gate(self.profile)

    @unittest.skipIf(os.name=="nt","publisher uses Linux worker locks")
    def test_publish_refuses_busy_or_failed_regression_then_stages(self):
        panel=self.root/"panel"
        panel.mkdir()
        env=b"PERCEPTION_CHANNEL=candidate\nPERCEPTION_BUILD=build-test\n"
        (self.root/"review.env").write_bytes(env)
        self.profile["env_sha256"]=g.sha(env)
        pin=panel/"pin.json"
        g.save(pin,dict(old=True))
        g.save(panel/"release_versions.json",dict(versions={}))
        def run(args,**kw):
            self.assertEqual(args[-1],"--regress")
            scratch=Path(args[-2]).parent
            g.save(scratch/"passed.json",self.report)
            g.save(scratch/"replay/binding.json",self.binding)
        with patch.multiple(g,ROOT=self.root,PIN=pin,PANEL=panel), \
                patch.object(release,"WORKER_LOCK",panel/"worker.lock"), \
                patch.object(release.subprocess,"run",side_effect=run) as runner:
            g.save(self.folder/"status.json",self.job)
            with self.assertRaises(RuntimeError):
                release.publish(self.profile)
            runner.assert_not_called()
            g.save(self.folder/"status.json",dict(self.job,state="review"))
            self.report["210"]["passed"]=False
            with self.assertRaises(ValueError):
                release.publish(self.profile)
            self.assertEqual(g.read(pin),dict(old=True))
            self.report["210"]["passed"]=True
            release.publish(self.profile)
            self.assertEqual(g.gate(g.read(pin))[1]["phase"],"pending")

    def test_paused_canary_still_waits_for_same_job(self):
        state=dict(phase="checking",job=self.folder.name)
        with patch.object(watch,"api",side_effect=[dict(bump_review_runtime=self.profile),
                                                   dict(job=dict(self.job,state="review",resumable=True))]):
            watch.inspect_release(self.profile,self.folder,state,123)
        self.assertEqual(state["phase"],"checking")

    def test_receipt_tampering_and_version_drift(self):
        pin=release.seal(self.profile,self.report,self.binding)
        folder,state=g.gate(pin)
        self.assertEqual(state["phase"],"pending")
        for field in ("build","fusion","head_sha256","router","stream"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                g.gate(dict(pin,**{field:"different"}))
        with (folder/"receipt.json").open("a") as f:
            f.write(" ")
        with self.assertRaises(ValueError):
            g.gate(pin)

    def test_real_api_accepts_only_verified_worker(self):
        for mismatch in (False,True):
            pin=release.seal(self.profile,self.report,self.binding)
            folder,state=g.gate(pin)
            state.update(phase="checking",job=self.job["id"],started=0)
            job=copy.deepcopy(self.job)
            if mismatch:
                job["schedule_stats"].pop("router_frames")
            with patch.object(g,"ROOT",self.root), patch.object(watch,"api",side_effect=[
                    dict(bump_review_runtime=pin),dict(job=job)]):
                watch.inspect_release(pin,folder,state,100)
            if mismatch:
                with self.assertRaises(ValueError):
                    g.gate(pin)
            else:
                self.assertEqual(g.gate(pin)[1]["evidence"]["classified"],1)

    def test_missing_classifier_rejected_even_with_correct_name(self):
        del self.hit["bump_head"]
        g.save(self.folder/"rows.json",[dict(hits=[self.hit])])
        with self.assertRaises(ValueError):
            g.evidence(self.job,self.profile,self.folder)

    def test_no_fresh_classifier_output_keeps_gate_closed(self):
        pin=release.seal(self.profile,self.report,self.binding)
        folder,state=g.gate(pin)
        state.update(phase="checking",job=self.job["id"],started=0)
        g.save(self.folder/"rows.json",[dict(hits=[dict(self.hit,reused_from="old")])])
        with patch.object(g,"ROOT",self.root),patch.object(watch,"api",side_effect=[
                dict(bump_review_runtime=pin),dict(job=self.job)]):
            watch.inspect_release(pin,folder,state,100)
        self.assertEqual(state["phase"],"checking")

    def test_reviews_after_long_scan_still_alert(self):
        pin=release.seal(self.profile,self.report,self.binding)
        folder,state=g.gate(pin)
        state.update(job=self.job["id"])
        g.save(self.folder/"status.json",dict(self.job,state="review",created=1))
        g.save(self.folder/"excluded.json",list(range(20)))
        with patch.object(g,"ROOT",self.root):
            result=watch.observe(pin,folder,state,{},state["since"])
        self.assertIn("确认率",result["alerts"][0]["message"])

    def test_resume_and_reuse_counts(self):
        self.job.update(scanned=19,inference_skipped=7)
        g.evidence(self.job,self.profile,self.folder)
        self.job.update(scanned=65,resume_count=1)
        g.evidence(self.job,self.profile,self.folder)

    def test_historical_incident_alarm_and_healthy_reference(self):
        old=dict(self.job,scanned=51390,matched=97)
        bad=dict(self.job,scanned=37440,matched=210)
        self.assertEqual(g.quality(old,{},100)[0],[])
        warnings,_=g.quality(bad,{},100,1,209)
        self.assertEqual(len(warnings),2)
        self.assertTrue(g.quality(dict(old,matched=0),{},100)[0])
        self.assertTrue(g.quality(dict(old,unreadable=4000),{},100)[0])
        _,prev=g.quality(old,{},100)
        self.assertTrue(g.quality(old,prev,401)[0])
        self.assertTrue(g.quality(dict(old,scanned=53390,matched=110),prev,200)[0])

    def test_monitor_never_writes_job(self):
        pin=release.seal(self.profile,self.report,self.binding)
        folder,state=g.gate(pin)
        self.job["config"]["bump_fusion"]="wrong"
        g.save(self.folder/"status.json",self.job)
        def snapshot():
            return {p.name:p.read_bytes() for p in self.folder.iterdir()}
        before=snapshot()
        with patch.object(g,"ROOT",self.root):
            result=watch.observe(pin,folder,state,{},42)
        self.assertTrue(result["alerts"])
        self.assertEqual(result["phase"],"blocked")
        self.assertEqual(before,snapshot())
