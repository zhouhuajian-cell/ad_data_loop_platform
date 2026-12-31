import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_rollout as rollout
from tsr_country import COUNTRIES,RouteTable,selected,digest,taxonomy
from tsr_fusion import merge
from tsr_mining import iou


class CountryApproval(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.manifest=self.root/"manifest.json"
        self.manifest.write_text("{}")
        routes={cc:dict(detector="v1",labels=["Other","Ban_NoEntry"],
                        assets={"Ban_NoEntry":{"approved":True}}) for cc in COUNTRIES}
        self.bundle=SimpleNamespace(data={"routes":routes},root=self.root,pin="fixture")
        self.metrics={f:dict(p=.9,r=.8) for f in ("frame","iou50","iou75","iou85")}

    def evidence(self,cc):
        pair=[dict(id=1,truth=True,before=True,after=True),
              dict(id=2,truth=False,before=False,after=False,independent=True,native_frame=True)]
        return dict(country=cc,release="fixture",frozen_sha256="freeze",
                    training_audit_sha256="test",negative_review_sha256="test",
                    gpu=dict(oom=0,minimum_free_mib=2048,real_job_verified=True),
                    simulation=dict(approved=True,tested=10,verified=10,previous_pass_lost=0),
                    frame_mining=pair,clip_mining=pair,fine_reference=pair)

    def test_only_passing_country_issued(self):
        row=dict(route="v1",active=self.metrics,v1=self.metrics,positive=4,negative=5,independent=True)
        report=self.root/"report.json"
        report.write_text(json.dumps(dict(release="fixture",countries={"AT":row,"BR":row},
                                    freeze_by_country={"AT":"freeze","BR":"freeze"})))
        for cc in ("AT","BR"):
            proof=self.evidence(cc)
            proof["gpu"]["oom"]=int(cc=="BR")
            (self.root/(cc+".json")).write_text(json.dumps(proof))
        with patch.object(rollout,"Release",return_value=self.bundle),patch.object(rollout,"checked"):
            passed,blocked=rollout.assess(self.manifest,report,self.root,["AT","BR"],self.root)
            self.assertEqual(list(passed),["AT"])
            self.assertIn("gpu",blocked["BR"])
            with self.assertRaises(ValueError):
                rollout.validate(self.bundle,dict(passed["AT"],country="BR"))
            Path(passed["AT"]["approval"]).write_text("{}")
            with self.assertRaises(ValueError):
                rollout.validate(self.bundle,passed["AT"])

    def test_pins_fail_closed_and_rollback_is_local(self):
        entry=lambda cc:dict(country=cc,manifest="fixture",release="x")
        with patch.object(rollout,"RouteTable"):
            p1,s1=rollout.update(self.root,{"AT":entry("AT"),"DE":entry("DE")},"")
            p2,s2=rollout.update(self.root,{"AT":"production"},s1)
            self.assertEqual(json.loads(p2.read_bytes())["countries"]["DE"],entry("DE"))
            self.assertEqual(json.loads(p1.read_bytes())["countries"]["AT"],entry("AT"))
            self.assertEqual(digest(p2),s2)
            with self.assertRaises(RuntimeError):
                rollout.update(self.root,{"DE":"production"},s1)
            with self.assertRaises(ValueError):
                rollout.update(self.root,{"DE":entry("AT")},s2)
        with self.assertRaises(ValueError):
            RouteTable(p1,s2)
        self.assertEqual((self.root/"current").read_text(),s2)

    def test_unqualified_native_negatives(self):
        row=dict(route="v1",active=self.metrics,v1=self.metrics,positive=4,negative=5,independent=True)
        proof=self.evidence("AT")
        proof["frame_mining"][1]["native_frame"]=False
        data=dict(country="AT",release="fixture",frozen_sha256="freeze",metrics=row,evidence=proof)
        self.assertIn("negative_frames",rollout.reasons(self.bundle,"AT",data))

    def test_sk_geometry_is_verification_only(self):
        original=dict(box=[2359,374,2546,546],score=.823,tsr_class="prohibition")
        specialist=dict(box=[2384,400,2515,522],score=.932,tsr_class="prohibition")
        truth=[2387,404,2512,517]
        self.assertLess(iou(original["box"],truth),.5)
        self.assertEqual(merge([original],[specialist],.6,"v1"),[original])
        result=merge([original],[specialist],.6,"v1",verification=True)
        self.assertEqual(len(result),2)
        self.assertGreater(iou(result[1]["box"],truth),.85)
        self.assertTrue(result[1]["verification_only"])
        for change in [dict(score=.79),dict(tsr_class="warning")]:
            self.assertEqual(merge([original],[dict(specialist,**change)],.6,"v1",verification=True),[original])
