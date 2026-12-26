"""RC3 cannot promote review candidates or substitute labels for independent truth."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_acceptance as gate
import tsr_rollout as rollout


class RC3Gate(unittest.TestCase):
    def setUp(self):
        self.bundle=SimpleNamespace(pin="e"*64,data={
            "v4":{"version":gate.RC3_VERSION},
            "routes":{"AT":{"detector":"v4","labels":["Other"],"assets":{}}}})
        rows=[]
        for i,(kind,truth) in enumerate((("ad",False),("back",False),
                                        ("gray_front",True),("night_electronic",True))):
            item=dict(id=i,truth=truth,before=truth,after=truth,
                      after_decision="front" if truth else "none",
                      review_source="human",source_sha256=str(i+1)*64,
                      reviewed=True,native_frame=True,independent=True)
            item["positive_kind" if truth else "negative_kind"]=kind
            rows.append(item)
        self.proof=dict(country="AT",release=self.bundle.pin,frozen_sha256="a"*64,
                        scope="auto_front",training_audit_sha256="b"*64,
                        negative_review_sha256="c"*64,frame_mining=rows,
                        clip_mining=deepcopy(rows),fine_reference=deepcopy(rows),
                        simulation=dict(approved=True,tested=2,verified=2,previous_pass_lost=0),
                        gpu=dict(oom=0,minimum_free_mib=2000,real_job_verified=True))
        self.metrics=dict(version=gate.RC3_VERSION,route="v4",graded=True,scope="auto_front",
                          independent=True,positive=11,negative=2)
        self.refs=("active","v1","v2","v3","v3_rc2","v4_rc1","v4_rc2","v4_rc21")
        for name in ("v4","auto_front",*self.refs):
            self.metrics[name]={k:gate.metric(10,1,1) for k in gate.V4_LEVELS}

    def reasons(self,proof=None,metrics=None):
        proof=deepcopy(self.proof if proof is None else proof)
        proof.setdefault("hard_review_sha256",rollout.hard_review_digest(proof))
        return rollout.reasons(self.bundle,"AT",dict(
            release=self.bundle.pin,country="AT",frozen_sha256="a"*64,
            metrics=self.metrics if metrics is None else metrics,evidence=proof))

    def test_every_baseline_required(self):
        self.assertEqual(self.reasons(),[])
        for ref in self.refs:
            missing=deepcopy(self.metrics)
            del missing[ref]
            self.assertIn(ref+".frame.invalid_metric",self.reasons(metrics=missing))
            for level in gate.V4_LEVELS:
                changed=deepcopy(self.metrics)
                changed[ref][level]=gate.metric(2,0,0)
                with self.subTest(ref=ref,level=level):
                    blocked=self.reasons(metrics=changed)
                    self.assertIn(ref+"."+level+".p",blocked)
                    self.assertIn(ref+"."+level+".r",blocked)

    def test_exact_ninety_blocks_even_when_all_baselines_equal(self):
        self.metrics.update(positive=10)
        for name in ("v4","auto_front",*self.refs):
            self.metrics[name]={k:gate.metric(9,1,1) for k in gate.V4_LEVELS}
        bad=self.reasons()
        for level in ("iou50","frame"):
            for axis in ("p","r"):
                self.assertIn("below_target."+level+"."+axis,bad)

    def test_manifest_forces_automatic_scope_and_version(self):
        for change in (dict(version="tsr-global-4.0-rc2.1"),dict(scope="review"),
                       dict(graded=1),dict(auto_front=None),dict(graded=False)):
            self.assertTrue(self.reasons(metrics=dict(self.metrics,**change)))
        for level in gate.V4_LEVELS:
            altered=deepcopy(self.metrics)
            altered["v4"][level]=gate.metric(2,0,0)
            self.assertIn("review_not_automatic",self.reasons(metrics=altered))

    def test_neither_faked_verification_nor_weak_labels_pass(self):
        self.metrics.update(hard_truth_verified=True,verified_ad_rear_negatives=True)
        for field,value in (("reviewed",False),("native_frame",False),("independent",False),
                            ("review_source","machine"),("synthetic",True),("pseudo_label",True),
                            ("country","DE"),("source_sha256","fake"),("review_only",True)):
            with self.subTest(field=field):
                proof=deepcopy(self.proof)
                proof["frame_mining"][2][field]=value
                self.assertIn("hard_sample_truth",self.reasons(proof))

    def test_hard_truth_is_required_per_slice(self):
        for i,kind in enumerate(("ad","back","gray_front","night_electronic")):
            proof=deepcopy(self.proof)
            proof["frame_mining"].pop(i)
            self.assertIn(kind+"_missing_truth",self.reasons(proof))
            proof=deepcopy(self.proof)
            record=proof["frame_mining"][i]
            record["after"]=not record["truth"]
            record["after_decision"]="front" if record["after"] else "review"
            self.assertIn(kind+"_regression",self.reasons(proof))

    def test_individual_review_cannot_be_counted_as_automatic(self):
        proof=deepcopy(self.proof)
        proof["frame_mining"][2]["after_decision"]="review"
        self.assertIn("review_not_automatic",self.reasons(proof))
        self.assertIn("review_not_automatic",self.reasons(dict(self.proof,scope="with_review")))
        proof=deepcopy(self.proof)
        proof["frame_mining"].append(dict(id=9,truth=True,before=True,after=True,after_decision="review"))
        self.assertIn("review_not_automatic",self.reasons(proof))

    def test_duplicate_frame_and_changed_annotation(self):
        proof=deepcopy(self.proof)
        proof["frame_mining"][1]["source_sha256"]=proof["frame_mining"][0]["source_sha256"]
        self.assertIn("invalid_hard_review",self.reasons(proof))
        proof=deepcopy(self.proof)
        proof["hard_review_sha256"]=rollout.hard_review_digest(proof)
        proof["frame_mining"][0]["source_sha256"]="f"*64
        self.assertIn("hard_review_digest",self.reasons(proof))


if __name__=="__main__":
    unittest.main()
