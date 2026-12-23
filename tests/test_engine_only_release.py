import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from perception_acceptance import production_check
import perception_engine_release as release
from perception_validation import digest


class EngineOnly(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.outputs={name:{str(i):[[i]] for i in range(count)}
                      for name,count in release.MINIMUM.items()}
        self.outputs["bump"]={str(i):[i%2,[i]] for i in range(74)}
        self.path=root/"replay.json"
        self.path.write_text(json.dumps(self.outputs))
        contract=dict(model_release="stable",policies={"thresholds":"unchanged"},
                      weights={"sign":"old"},reference_sha256=digest(self.outputs))
        permit=dict(kind="engine-only",model_release="stable",build="tested",shadow_enabled=False,
                    policy_directory=str(root),contract=str(root/"contract.json"),
                    reference=str(root/"baseline.json"),replay=str(self.path),
                    parity=release.parity(self.outputs,self.outputs))
        for name,value in (("permit",permit),("contract",contract),("baseline",self.outputs)):
            (root/(name+".json")).write_text(json.dumps(value))
        for context in (patch.dict(os.environ,dict(PERCEPTION_CHANNEL="production",
                     PERCEPTION_RELEASE_KIND="engine-only",PERCEPTION_ENGINE_PERMIT=str(root/"permit.json"),
                     PERCEPTION_ENGINE_PERMIT_SHA256=digest(permit),
                     PERCEPTION_STABLE_CONTRACT_SHA256=digest(contract)),clear=True),
                     patch.object(release,"policy_snapshot",return_value=contract["policies"]),
                     patch.object(release,"weights_snapshot",return_value=contract["weights"])):
            context.start()
            self.addCleanup(context.stop)

    def test_requires_exact_match(self):
        production_check("tested")
        with self.assertRaises(ValueError):
            production_check("different")
        for name in ("weights_snapshot","policy_snapshot"):
            with patch.object(release,name,return_value={"changed":"yes"}), self.assertRaises(ValueError):
                production_check("tested")
        with patch.dict(os.environ,PERCEPTION_LEARNING_MODEL="new"), self.assertRaises(ValueError):
            production_check("tested")

    def test_missing_or_changed_output_blocks(self):
        for name in release.MINIMUM:
            changed=dict(self.outputs)
            changed[name]={}
            self.path.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):
                production_check("tested")
        self.outputs["bump"]["1"]=[1,[]]
        self.path.write_text(json.dumps(self.outputs))
        with self.assertRaises(ValueError):
            production_check("tested")

    def test_model_upgrade_does_not_accept_engine_permit(self):
        del os.environ["PERCEPTION_RELEASE_KIND"]
        with self.assertRaises(KeyError):
            production_check("tested")
