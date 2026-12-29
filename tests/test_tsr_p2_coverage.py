import copy
import unittest

from tools.tsr_p2_coverage import assess


class TestCoverage(unittest.TestCase):
    def setUp(self):
        self.a = [0, 0, 10, 10]
        self.b = [12, 0, 20, 10]
        self.targets = [dict(target_id="a", box=self.a, usable=True),
                        dict(target_id="b", box=self.b, usable=False)]
        self.obj = dict(target_id="a", source_bbox=self.a, bbox=[0, 0, 12, 10])
        self.r = dict(frame=dict(width=20, height=10, targets=self.targets),
                      objects=[self.obj])
        self.truth = [dict(category="sign", bbox=x) for x in (self.a, self.b)]
        self.fp = dict(target_id="b", action="false_positive", review_id="second")

    def test_empty_single(self):
        self.targets.pop()
        for value in (None, []):
            result = assess(self.r, value)
            self.assertEqual(result["status"], "missing_truth")
            self.assertEqual(result["remaining_targets"], 0)
            self.assertEqual(result["unresolved"], 1)

    def test_exact_and_pure(self):
        before = copy.deepcopy((self.r, self.truth))
        self.assertEqual(assess(self.r, self.truth),
                         dict(status="covered", remaining_targets=1, unresolved=0, issues=[]))
        self.assertEqual(before, (self.r, self.truth))

    def test_unusable_and_false_positive(self):
        truth = self.truth[:1]
        self.assertEqual(assess(self.r, truth)["unresolved"], 1)
        self.assertEqual(assess(self.r, truth, [self.fp])["status"], "covered")
        for actions in ([self.fp, self.fp], [dict(self.fp, review_id=" ")],
                        [dict(self.fp, target_id="unknown")], [dict(self.fp, action="ignore")]):
            self.assertEqual(assess(self.r, truth, actions)["status"], "review")

    def test_exact_source_required(self):
        self.truth[0]["bbox"] = [1, 0, 10, 10]
        result = assess(self.r, self.truth, [dict(self.fp, target_id="a")])
        self.assertIn("missing_exact_source", result["issues"])
        self.assertEqual(result["unresolved"], 1)

    def test_ambiguity_and_conflicts(self):
        self.targets[1]["box"] = [13, 0, 19, 10]
        match = dict(self.fp, action="match", bbox=self.b)
        self.assertIn("inexact_match", assess(self.r, self.truth)["issues"])
        self.assertEqual(assess(self.r, self.truth, [match])["status"], "covered")
        self.targets.append(dict(target_id="c", box=[14, 0, 20, 10]))
        result = assess(self.r, self.truth, [match, dict(match, target_id="c")])
        self.assertEqual(result["unresolved"], 2)
        self.assertIn("conflicting_matches", result["issues"])
        self.truth.append(dict(category="extra", bbox=[13, 0, 18, 10]))
        self.assertIn("ambiguous_match", assess(self.r, self.truth)["issues"])

    def test_collision(self):
        self.obj["bbox"] = [0, 0, 13, 10]
        self.assertIn("candidate_occlusion", assess(self.r)["issues"])
        self.assertIn("truth_occlusion", assess(self.r, self.truth)["issues"])
        self.targets[1]["usable"] = True
        self.r["objects"].append(dict(target_id="b", source_bbox=self.b, bbox=self.b))
        self.assertIn("replacement_overlap", assess(self.r, self.truth)["issues"])

    def test_duplicates(self):
        self.assertIn("duplicate_truth_box", assess(self.r, self.truth * 2)["issues"])
        self.targets.append(dict(self.targets[1], target_id="c"))
        self.assertIn("duplicate_target_box", assess(self.r, self.truth)["issues"])
        self.r["objects"].append(self.obj)
        self.assertIn("invalid_replacement_id", assess(self.r, self.truth)["issues"])

    def test_invalid(self):
        for box in ([False, 0, 2, 3], [-1, 0, 2, 3], [1, 1, 1, 2], [0, 0, 21, 10]):
            self.truth[1]["bbox"] = box
            self.assertIn("invalid_truth", assess(self.r, self.truth)["issues"])
            self.obj["bbox"] = box
            self.assertIn("invalid_replacement", assess(self.r, self.truth)["issues"])
        self.assertEqual(assess({}, [{}])["status"], "review")
