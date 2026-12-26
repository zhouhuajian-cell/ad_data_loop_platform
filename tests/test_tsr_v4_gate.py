import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_acceptance as gate
import tsr_rollout as rollout


class V4Gate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        route=dict(detector="v4",labels=["Other"],assets={})
        self.bundle=SimpleNamespace(data={"routes":{"AT":route,"BR":route}},pin="e"*64,root=self.root)
        self.manifest=self.root/"manifest.json"
        self.manifest.write_text(json.dumps(self.bundle.data))
        evidence=[]
        for i,kind in enumerate([None,"ad","back"]):
            evidence.append(dict(id=i,truth=not i,before=not i,after=not i,independent=True,
                                 reviewed=True,native_frame=True,negative_kind=kind))
        self.proof=dict(country="AT",release=self.bundle.pin,frozen_sha256="a"*64,
                        training_audit_sha256="b"*64,negative_review_sha256="c"*64,
                        simulation=dict(approved=True,tested=12,verified=12,previous_pass_lost=0),
                        gpu=dict(oom=0,minimum_free_mib=2048,real_job_verified=True),
                        frame_mining=evidence,clip_mining=copy.deepcopy(evidence),
                        fine_reference=copy.deepcopy(evidence))
        self.metrics=dict(route="v4",positive=2,negative=2,independent=True)
        for name in ("v4","active","v1","v2","v3","v3_rc2"):
            self.metrics[name]={k:gate.metric(1,1,1) for k in ("frame","iou50","iou75","iou85")}

    def reasons(self):
        return rollout.reasons(self.bundle,"AT",dict(country="AT",release=self.bundle.pin,
            frozen_sha256="a"*64,metrics=self.metrics,evidence=self.proof))

    def test_compares_all_axes_against_all_baselines(self):
        self.assertEqual(self.reasons(),[])
        for version in ("active","v1","v2","v3","v3_rc2"):
            for level in ("frame","iou50","iou75","iou85"):
                with self.subTest(version=version,level=level):
                    self.metrics[version][level]=gate.metric(2,0,0)
                    self.assertIn(version+"."+level+".p",self.reasons())
                    self.assertIn(version+"."+level+".r",self.reasons())
                    self.metrics[version][level]=gate.metric(1,1,1)

    def test_malformed_or_empty_result_never_passes(self):
        for name in ("active","v1","v2","v3","v3_rc2","v4"):
            original=self.metrics.pop(name)
            self.assertTrue(self.reasons())
            self.metrics[name]=original
            for bad in (float("nan"),float("inf"),True,None,.83,-.1):
                self.metrics[name]["iou50"]["r"]=bad
                self.assertTrue(self.reasons())
            self.metrics[name]["iou50"]=gate.metric(1,1,1)
            self.metrics[name]["frame"]=gate.metric(0,0,0)
            self.assertTrue(self.reasons())
            self.metrics[name]["frame"]=gate.metric(1,1,1)
        self.metrics["merged"]=self.metrics["active"]
        self.assertIn("policy",self.reasons())

    def test_compatible_support_and_positive_negative_counts(self):
        self.metrics["v3_rc2"]["iou75"]=gate.metric(1,1,2)
        self.assertIn("v3_rc2.iou75.support",self.reasons())
        self.metrics["v3_rc2"]["iou75"]=gate.metric(1,1,1)
        self.metrics["positive"]=3
        self.assertIn("active.frame.support",self.reasons())
        self.metrics["negative"]=False
        self.assertIn("missing_positive_or_negative",self.reasons())

    def test_proof_must_supply_reviewed_native_ad_and_back(self):
        self.metrics["verified_ad_rear_negatives"]=True
        for item in self.proof["frame_mining"][1:]:
            for key in ("native_frame","independent","reviewed"):
                item[key]=False
                self.assertIn("ad_rear_truth",self.reasons())
                item[key]=True
            item["after"]=True
            self.assertIn(item["negative_kind"]+"_negative_replay",self.reasons())
            item["after"]=False
        self.proof["frame_mining"].pop()
        self.assertIn("back_negative_replay",self.reasons())
        self.proof=None
        self.assertTrue(self.reasons())

    def test_proof_and_business_integrity(self):
        self.proof["gpu"]["minimum_free_mib"]=float("nan")
        self.assertIn("gpu",self.reasons())
        self.proof["gpu"]["minimum_free_mib"]=2048
        self.proof["simulation"]["verified"]=13
        self.assertIn("simulation",self.reasons())
        self.proof["training_audit_sha256"]="not-a-digest"
        self.assertIn("provenance",self.reasons())
        self.proof["clip_mining"][1]["after"]=True
        self.assertIn("clip_mining",self.reasons())
        self.proof["country"]="BR"
        self.assertIn("evidence_identity",self.reasons())

    def test_legacy_replays_and_approval_cannot_skip_v4(self):
        with self.assertRaisesRegex(ValueError,"V4"):
            gate.evaluate(self.root,self.manifest)
        with self.assertRaisesRegex(ValueError,"V4"):
            gate.require_gate(self.bundle)

    def test_country_isolation_and_diagnostic_rejection(self):
        report=self.root/"report.json"
        data=dict(release=self.bundle.pin,countries=dict(AT=self.metrics,BR=self.metrics),
                  freeze_by_country=dict(AT="a"*64,BR="b"*64))
        report.write_text(json.dumps(data))
        for cc in ("AT","BR"):
            proof=dict(self.proof,country=cc,frozen_sha256=data["freeze_by_country"][cc])
            if cc=="BR":
                proof["gpu"]=None
            (self.root/(cc+".json")).write_text(json.dumps(proof))
        with patch.object(rollout,"Release",return_value=self.bundle):
            eligible,blocked=rollout.assess(self.manifest,report,self.root,["AT","BR"],self.root)
            self.assertEqual(set(eligible),{"AT"})
            self.assertEqual(set(blocked),{"BR"})
            self.assertEqual(rollout.validate(self.bundle,eligible["AT"]),"AT")
            report.write_text(json.dumps(dict(data,diagnostic_only=True)))
            eligible,blocked=rollout.assess(self.manifest,report,self.root,["AT"],self.root)
            self.assertFalse(eligible)
            self.assertIn("diagnostic_only",blocked["AT"])
