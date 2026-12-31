import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_v2_trial as trial


class V2ReviewTests(unittest.TestCase):
    def test_only_pinned_primary(self):
        options=dict(mode="object",detector=trial.WEIGHT,tsr_route=dict(sha256=trial.SHA256),
                     validation_only=True,road_sampling={"version":"test"},
                     expand=False,reuse_tags=False,incremental=False)
        with patch.object(Path,"read_bytes",return_value=b"sample"),patch.object(trial.hashlib,"sha256") as sha:
            sha.return_value.hexdigest.return_value=trial.SHA256
            trial.validate(options,trial.WEIGHT)
            for change in [dict(expand=True),dict(reuse_tags=True),dict(incremental=True),
                           dict(validation_only=False),dict(detector="tsr_sign.pt"),dict(condition="red")]:
                with self.assertRaises(ValueError):
                    trial.validate(dict(options,**change),trial.WEIGHT)
            sha.return_value.hexdigest.return_value="changed"
            with self.assertRaises(ValueError):
                trial.validate(options,trial.WEIGHT)
