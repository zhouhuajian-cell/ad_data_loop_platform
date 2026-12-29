import unittest
from tools.qc3_review import BASE,CANDIDATE,compare,summary


def row(sha,loc="original",rc=True,defects=()):
    return dict(model={"sha256":sha},index=0,attempt=0,asset="example",sha="source",
                box=[1,2,31,32],bbox=[1,2,31,32],jpeg_sha="output",rc10m=rc,pixel=True,
                status="passed" if loc=="original" else "unchecked",
                square_qc=dict(location=loc,defects=list(defects),class_id=4))


class ReviewTest(unittest.TestCase):
    def test_protect_original(self):
        q = compare([row(BASE)],[row(CANDIDATE,"missing")])
        self.assertEqual(q[0]["route"],"retain_original")
        self.assertFalse(q[0]["training_eligible"])

    def test_no_auto_promotion(self):
        for rc,defs,route in [(True,(),"candidate_review"),(False,(),"unconfirmed"),
                              (True,("edge",),"defect_review")]:
            q = compare([row(BASE,"wide",rc,defs)],[row(CANDIDATE,"original",rc,defs)])
            self.assertEqual(q[0]["route"],route)
            self.assertEqual(summary(q)["candidate_direct"]["pairs"],int(rc))

    def test_mismatches(self):
        for new in [[],[row(BASE)],[dict(row(CANDIDATE),jpeg_sha="different")]]:
            with self.assertRaises(ValueError):
                compare([row(BASE)],new)
