import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from check_bump_reviews import compare


class Reviews(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(key="a", hits=[1]), dict(key="b", hits=[])]
        self.baseline = {"a","b"}

    def test_pending_is_not_negative(self):
        report = compare(self.rows, self.baseline, {"a"}, set())
        self.assertEqual(report["pending"], 1)
        self.assertFalse(report["passed"])
        self.assertNotIn("candidate", report)

    def test_retention_and_precision(self):
        report = compare(self.rows, self.baseline, {"a"}, {"b"})
        self.assertTrue(report["passed"])
        self.assertEqual(report["candidate"]["precision"], 1)
        report = compare(self.rows, self.baseline, {"b"}, {"a"})
        self.assertFalse(report["passed"])
        self.assertEqual(report["lost_confirmed"], ["b"])
        self.assertFalse(compare(self.rows, set(), set(), self.baseline)["passed"])

    def test_conflict_duplicate_and_unknown(self):
        for rows, yes, no in [(self.rows, {"a"}, {"a"}), (self.rows*2, set(), set()),
                              (self.rows, {"c"}, set())]:
            with self.assertRaises(ValueError):
                compare(rows, self.baseline, yes, no)
