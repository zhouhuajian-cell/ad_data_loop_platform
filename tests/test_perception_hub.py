import os
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock,patch
from collections import Counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import perception_hub as hub


class Hub(unittest.TestCase):
    def test_busy_evaluation_leaves_no_partial_results(self):
        import tempfile
        from hub_evaluation import evaluate
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"run100"
            cmd=[sys.executable,"-c","import pathlib,sys; p=pathlib.Path(sys.argv[1]); p.mkdir(); "
                 "raise RuntimeError('GPU service: scene_vote busy; retry_after_s=30')",str(out)]
            health=dict(vote_retry_after_s=0,vote_resident=False)
            with self.assertRaises(SystemExit) as busy:
                evaluate(cmd,out,health)
            self.assertEqual(busy.exception.code,75)
            self.assertEqual(list(Path(tmp).iterdir()),[])
            cmd[2]=cmd[2].split("raise")[0]+"(p/'report.json').touch(); (p/'predictions.json').touch()"
            evaluate(cmd,out,health)
            self.assertTrue((out/"report.json").exists())
            with self.assertRaises(FileExistsError):
                evaluate(cmd,out,health)

    def test_vote_rechecked_before_eviction(self):
        worker=Mock(child=None)
        engine=hub.UnifiedEngine(Mock(counts=Counter(),cache={"model":1}),worker)
        with patch.object(hub.time,"monotonic",return_value=0) as clock:
            engine.admit("scene_vote")
            engine.admit("image")
            clock.return_value=59.8
            engine.admit("health")
            with self.assertRaises(hub.VoteBusy) as busy:
                engine.run("scene_vote",dict(_policy="experiment"),[])
            self.assertEqual(busy.exception.retry_after,1)
            self.assertEqual(engine.cache,{"model":1})
            worker.vote.assert_not_called()
            clock.return_value=60
            engine.admit("scene_vote")
            engine.backend.run.side_effect=lambda *_:setattr(clock,"return_value",130)
            engine.run("image",dict(_policy="review"),[])
            with self.assertRaises(hub.VoteBusy):
                engine.admit("scene_vote")

    def test_health_while_locked(self):
        engine=hub.UnifiedEngine(Mock(counts=Counter(),cache={}),Mock(child=object()))
        scheduler=Mock(pending=[1])
        with engine.mutex:
            meta=engine.health(scheduler,{},dict(manifest={}))
        self.assertEqual(meta["pending"],1)
        self.assertTrue(meta["hub"]["vote_resident"])
        self.assertEqual(meta["hub"]["vote_retry_after_s"],0)
        scheduler.thread.is_alive.return_value=False
        with self.assertRaises(RuntimeError):
            engine.health(scheduler,{},dict(manifest={}))

    def test_kill_fallback_and_unreaped_process(self):
        for final in [0,hub.subprocess.TimeoutExpired("vote",5)]:
            worker=hub.VoteWorker({})
            child=worker.child=Mock()
            child.wait.side_effect=[hub.subprocess.TimeoutExpired("vote",n) for n in (6,10)]+[final]
            if final:
                with self.assertRaises(hub.subprocess.TimeoutExpired):
                    worker.close()
                self.assertIs(worker.child,child)
            else:
                worker.close()
                self.assertIsNone(worker.child)
            child.terminate.assert_called_once()
            child.kill.assert_called_once()
            self.assertEqual([c.kwargs["timeout"] for c in child.wait.call_args_list],[6,10,5])

    def test_live_registration_must_match_platform(self):
        from check_perception_hub import validate_states
        builds=dict(production="p",review="r",experiment="e")
        state=dict(config="digest",pid=123,quarantined=[],version="1",builds=builds)
        runtime=dict(versions=dict(perception_hub="1"),bump_review_runtime=dict(build="r"),
                     perception_runtime=dict(build="p",hub=dict(version="1",registry_sha256="digest",
                         profiles={k:dict(build=v) for k,v in builds.items()})))
        validate_states([state]*3,"digest",runtime)
        for change in (dict(config="wrong"),dict(quarantined=["review"]),dict(pid=9),dict(version="2")):
            with self.assertRaises((ValueError,RuntimeError)):
                validate_states([state,dict(state,**change)],"digest",runtime)
        runtime["bump_review_runtime"]["build"]="other"
        with self.assertRaises(ValueError):
            validate_states([state]*3,"digest",runtime)

    def test_only_server_can_choose_a_policy_and_priority(self):
        profile=dict(build="frozen",role="review",ops=["image"],manifest=dict(registry=["encoder"]))
        info=dict(build="frozen",op="image",params={"name":"encoder"},priority=0)
        checked=hub.authorize(profile,info)
        self.assertEqual(checked["priority"],1)
        self.assertEqual(checked["params"]["_policy"],"review")
        self.assertNotIn("_policy",info["params"])
        for change in [dict(build="other"),dict(op="scene_vote"),dict(params={"name":"bad"}),
                       dict(params=dict(name="encoder",_policy="production"))]:
            with self.assertRaises(ValueError):
                hub.authorize(profile,dict(info,**change))

    def test_experiment_environment_does_not_inherit_production(self):
        env=dict(PERCEPTION_CHANNEL="candidate",PERCEPTION_BUILD="exp")
        with patch.dict(os.environ,dict(PERCEPTION_SOCKET="official",PERCEPTION_ENGINE_PERMIT="x",UE5_BUMP_HEAD="y")):
            clean=hub.environment(dict(env=env,build="exp"))
            self.assertNotIn("PERCEPTION_ENGINE_PERMIT",clean)
            self.assertNotIn("PERCEPTION_SOCKET",clean)
            self.assertNotIn("UE5_BUMP_HEAD",clean)
        with self.assertRaises(ValueError):
            hub.environment(dict(env=dict(env,PERCEPTION_SOCKET="x"),build="exp"))

    def test_missing_candidate_quarantined_missing_production_fatal(self):
        cfg=dict(profiles=dict.fromkeys(hub.ROLES))
        with patch.dict(os.environ,PERCEPTION_CHANNEL="production"),patch.object(
                hub,"inspect_profile",return_value={}),patch.object(
                hub,"register_role",side_effect=[1,ValueError("missing head"),3]):
            self.assertEqual(hub.register(cfg),{"production":1,"experiment":3})
        with patch.dict(os.environ,PERCEPTION_CHANNEL="production"),patch.object(
                hub,"inspect_profile",side_effect=ValueError("permit failed")):
            with self.assertRaises(ValueError):
                hub.register(cfg)

    def test_engine_releases_experimental_memory_before_serving_production(self):
        backend=Mock(counts=Counter(),cache={})
        worker=Mock(child=object())
        engine=hub.UnifiedEngine(backend,worker)
        backend.run.side_effect=lambda *args:worker.close.assert_called_once()
        engine.run("image",dict(_policy="production"),[])
        backend.run.assert_called_once_with("image",{},[])
        with self.assertRaises(ValueError):
            engine.run("scene_vote",dict(_policy="production"),[])
        worker.vote.assert_not_called()

    def test_registry_denies_drift(self):
        core=dict(protocol="v3",schema="x",code=dict(perception_rpc="1",perception_server="2",
                  bump_router="3"),specialists=dict(router=dict(sha256="4"),backbone=dict(sha256="5")),
                  artifacts={"model":[["file",123,456]]})
        hub.validate_shared(core,core,{"bump_scores"})
        for change in (dict(protocol="v4"),dict(code={}),dict(artifacts={"model":[]}),
                       dict(specialists=dict(core["specialists"],router=dict(sha256="other")))):
            with self.assertRaises(ValueError):
                hub.validate_shared(core,dict(core,**change),{"bump_scores"})

