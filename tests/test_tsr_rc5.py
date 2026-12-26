import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
if not sys.platform.startswith("linux"):
    raise unittest.SkipTest("the training lease and P2 worker require Linux")
import tsr_rc5_chain as chain
import tsr_rc5_detector as worker
from tsr_rc5_eval import join
from tsr_rc4_summary import verify_face_scope
from tsr_country import digest


class P2Tests(unittest.TestCase):
    def test_predecessor_requires_every_stage(self):
        paths=["run-44/external/paired.json","joint-44/joint.json","filter-full/verification.json",
               "rank-44/ranked.json"]
        normal=dict(stage="review_required",complete=True,reports=dict.fromkeys(paths,"h"),
                    workers=dict.fromkeys(paths,"inactive"),errors=[],approved=[])
        self.assertTrue(chain.prior_done(normal))
        for field,value in (("complete",False),("stage","failed"),("errors",["failed"]),
                            ("reports",dict.fromkeys(paths[1:])),("workers",{"train":"active"})):
            self.assertFalse(chain.prior_done(dict(normal,**{field:value})))

    def test_gpu_high_water_and_extrapolation(self):
        sample=dict(size=1280,peak_mib=4300,min_free_mib=5400,oom=False)
        self.assertTrue(chain.admissible(sample,1408))
        self.assertFalse(chain.admissible(sample,1536))
        for f,v in (("oom",True),("min_free_mib",2999),("peak_mib",6000),("peak_mib",0)):
            self.assertFalse(chain.admissible(dict(sample,**{f:v}),1280))

    def test_architecture_requires_p2(self):
        class Dummy:
            stride=[4,8,16,32]
            model=[SimpleNamespace(nc=7)]
            def parameters(self):
                yield SimpleNamespace(numel=lambda:25054172)
        network=Dummy()
        worker.check_model(network)
        network.stride=[8,16,32]
        with self.assertRaises(ValueError):
            worker.check_model(network)

    def test_tiles_cannot_displace_primary(self):
        h=dict(box=[4,6,30,40],score=.55)
        duplicate=dict(box=[6,7,30,39],score=.89)
        extra=dict(box=[48,60,80,101],score=.4)
        self.assertEqual(join([h],[duplicate,extra]),[h,extra])

    def test_filter_provenance(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            test=worker.PINS["holdout-all/test.json"]
            for name in ("freeze.json","paired.json"):
                (root/name).write_text(json.dumps(dict(test=test)))
            (root/"paired.jsonl").write_text("{}")
            face=dict(freeze=digest(root/"freeze.json"),proposals=digest(root/"paired.jsonl"))
            self.assertEqual(verify_face_scope(root,root,face)["test"],test)
            self.assertNotIn("test",face)
            for k in ("test","freeze","proposals"):
                with self.assertRaises(ValueError):
                    verify_face_scope(root,root,dict(face,**{k:"0"*64}))

    def test_unverified_source_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)
            (path/"prepare.json").write_text("{}")
            with self.assertRaises(ValueError):
                worker.check_manifest(path)
