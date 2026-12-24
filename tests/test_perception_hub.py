import os
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock,patch
from collections import Counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import perception_hub as hub


class Hub(unittest.TestCase):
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

