import sys
import tempfile
import unittest
import json
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import road_sampling as road


class Sampling(unittest.TestCase):
    def test_cadence_order_and_fallback(self):
        paths=[f"/d/2M/{1000-i}_{1000000+i*100}_0.jpg" for i in range(300)]
        scores=([.19,.10,.1],[.09,.1,.07],None)
        evidence=dict(source="p",prompts=road.PROMPTS,
                      windows=[dict(parent="/d/2M",start=i,path=paths[i+50],scores=scores[i//100])
                               for i in (0,100,200)])
        out=road.plan(paths[::-1],evidence)
        self.assertEqual(out["files"],paths[:100:10]+paths[100::3])
        self.assertEqual(out["stats"]["highway"]["selected"],10)
        self.assertEqual(out["stats"]["urban"]["selected"],34)
        self.assertEqual(out["stats"]["uncertain"]["selected"],33)
        with self.assertRaises(ValueError):
            road.plan(paths,dict(evidence,prompts=[]))

    def test_changed_plan_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            raw=json.dumps(dict(version=road.VERSION,hub="h",files=["/camera/1.jpg"])).encode()
            file=d/"road-plan.json"
            file.write_bytes(raw)
            pin=dict(sha256=road.sha(raw),worker=road.sha(Path(road.__file__).read_bytes()))
            cfg=dict(road_sampling=pin,fusion_models={"sampling":pin},stride=1,per_second=False,
                     expand=False,incremental=False,tsr_hub="h",source_root="/camera")
            road.validate(d,cfg)
            with self.assertRaises(ValueError):
                road.validate(d,dict(cfg,expand=True))
            file.write_bytes(raw+b" ")
            with self.assertRaises(ValueError):
                road.validate(d,cfg)
