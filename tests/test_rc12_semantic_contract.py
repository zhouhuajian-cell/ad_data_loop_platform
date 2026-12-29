import json
import unittest

from tools.rc12_semantic_contract import compare_signs


def evidence(role, kind, **fields):
    return dict(role=role, evidence_id=role + "-1", kind=kind,
                confidence=.9, reviewed=True, **fields)


def original(kind="crosswalk", **fields):
    return evidence("original", kind, **fields)


def asset(kind="crosswalk", **fields):
    return evidence("asset", kind, **fields)


def pair(left, right):
    return compare_signs(left, right, minimum_confidence=.8)


class SemanticContractTest(unittest.TestCase):
    def test_page_86_keeps_visible_digits_without_fabricating_rule(self):
        result = pair(original(), asset("blue_number", visible_text="60"))
        self.assertEqual(result["original"]["kind"], "crosswalk")
        self.assertIsNone(result["original"]["value"])
        self.assertEqual(result["asset"]["visible_text"], "60")
        self.assertEqual(result["asset"]["kind"], "unknown")
        self.assertIsNone(result["asset"]["unit"])
        self.assertIsNone(result["asset"]["value"])
        self.assertEqual(result["comparison"], "review")
        json.dumps(result, allow_nan=False)

    def test_same_digits_distinct_function(self):
        speed = dict(value=60, unit="km/h")
        result = pair(original("speed_limit", **speed), asset("advisory_speed", **speed))
        self.assertEqual(result["comparison"], "different")
        self.assertEqual(result["original"]["value"], 60)
        self.assertEqual(result["asset"]["unit"], "km/h")
        self.assertEqual(result["original"]["confidence"], .9)
        self.assertEqual(result["asset"]["kind"], "advisory_speed")

    def test_equal_requires_equal_function_value_and_unit(self):
        left = original("speed_limit", value=60, unit="mph")
        for n, unit, expected in [(60, "mph", "same"), (60, "km/h", "different"),
                                  (50, "mph", "different")]:
            self.assertEqual(pair(left, asset("speed_limit", value=n, unit=unit))["comparison"], expected)
        self.assertEqual(pair(original(), asset())["comparison"], "same")

    def test_no_transfer_or_guess(self):
        for left in [None, {}, asset(), original("prohibition"), original("speed_limit_60"),
                     dict(original(), reviewed=False), dict(original(), reviewed="yes"),
                     dict(original(), evidence_id=" "), original(value=60),
                     original("speed_limit", value=60), original("speed_limit", unit="mph"),
                     original("speed_limit", value=60, unit="kph"),
                     original("speed_limit", value=60, unit="mph", visible_text="80")]:
            with self.subTest(left=left):
                result = pair(left, asset())
                self.assertEqual(result["original"]["kind"], "unknown")
                self.assertEqual(result["asset"]["kind"], "crosswalk")
                self.assertEqual(result["comparison"], "review")

    def test_duplicate_evidence_cannot_confirm_both_sides(self):
        result = pair(original(), dict(asset(), evidence_id="original-1"))
        self.assertEqual(result["comparison"], "review")
        self.assertEqual(result["asset"]["kind"], "unknown")

    def test_invalid_scores_and_values_fail_closed(self):
        for score in [None, True, "1", -.1, .79, 1.1, float("nan"), float("inf")]:
            result = pair(dict(original(), confidence=score), asset())
            self.assertEqual(result["original"]["kind"], "unknown")
            json.dumps(result, allow_nan=False)
        for value in [True, 0, -1, 3.5, "60", 1000]:
            result = pair(original("speed_limit", value=value, unit="mph"), asset())
            self.assertEqual(result["original"]["kind"], "unknown")
        for threshold in [True, None, -1, 1.1, float("nan")]:
            with self.assertRaises(ValueError):
                compare_signs(original(), asset(), minimum_confidence=threshold)
