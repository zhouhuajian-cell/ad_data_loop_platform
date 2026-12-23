import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from check_bump_reviews import compare, complete_review


class Reviews(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(key="a", hits=[1]), dict(key="b", hits=[])]
        self.baseline = {"a","b"}

    def test_pending_is_not_negative(self):
        report = compare(self.rows, self.baseline, {"a"}, set())
        self.assertEqual(report["pending"], 1)
        self.assertFalse(report["passed"])
        self.assertNotIn("candidate", report)
        self.assertEqual(report["reviewed_only"]["total"], 1)
        self.assertEqual(report["reviewed_only"]["baseline"]["precision"], 1)
        report = compare(self.rows, self.baseline, set(), {"b"})
        self.assertIsNone(report["reviewed_only"]["candidate"]["recall"])
        self.assertIsNone(report["reviewed_only"]["candidate"]["precision"])

    def test_retention_and_precision(self):
        report = compare(self.rows, self.baseline, {"a"}, {"b"})
        self.assertTrue(report["passed"])
        self.assertEqual(report["candidate"]["precision"], 1)
        report = compare(self.rows, self.baseline, {"b"}, {"a"})
        self.assertFalse(report["passed"])
        self.assertEqual(report["lost_confirmed"], ["b"])
        self.assertFalse(compare(self.rows, set(), set(), self.baseline)["passed"])

    def test_relative_improvement_is_not_release_acceptance(self):
        rows = self.rows + [dict(key="c", hits=[1])]
        report = compare(rows, {"a","b","c"}, {"a"}, {"b","c"})
        self.assertTrue(report["non_regression"])
        self.assertFalse(report["passed"])
        self.assertIn("p_below_floor", report["issues"])

    def test_conflict_duplicate_and_unknown(self):
        for rows, yes, no in [(self.rows, {"a"}, {"a"}), (self.rows*2, set(), set()),
                              (self.rows, {"c"}, set())]:
            with self.assertRaises(ValueError):
                compare(rows, self.baseline, yes, no)

    def test_batch_verdict_bound_to_members_and_decisions(self):
        import hashlib
        record = dict(job="job",count=2,approved=["a"],
                      sorted_keys_sha256=hashlib.sha256(b"a\nb").hexdigest())
        self.assertEqual(complete_review("job",self.baseline,{"a"},set(),record),({"a"},{"b"}))
        for keys,yes,no in [({"a","c"},{"a"},set()),(self.baseline,{"b"},set()),
                            (self.baseline,set(),{"a"})]:
            with self.assertRaises(ValueError):
                complete_review("job",keys,yes,no,record)
