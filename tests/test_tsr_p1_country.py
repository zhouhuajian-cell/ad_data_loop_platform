import copy
import unittest

from tools.tsr_p1_country import evaluate, lower


def fixture():
    rows = []
    for split in ("dev", "accept", "audit"):
        for i in range(40):
            uid = split + str(i)
            rows.append(dict(country="RO", version="v1", id=uid, digest=uid, group=uid,
                             split=split, stratum="night", source="human", reviewer="r",
                             independent=True, score=.9 if i < 30 else .1,
                             quality=.8 if i < 20 else .2, label=i < 20))
    return dict(country="RO", existing=False, version="v1", withdrawn=[], rows=rows)


class CountryTest(unittest.TestCase):
    def test_manual_only(self):
        for existing in (True, False):
            data = fixture()
            data["existing"] = existing
            out = evaluate(data)
            self.assertEqual(out["recommendation"], dict(min_score=.9, min_quality=.75))
            self.assertFalse(out["auto_release"] or out["auto_update"])
            self.assertEqual(out["evidence"]["accept"]["tn"], 20)

    def test_empty(self):
        data = fixture()
        data["rows"] = []
        self.assertEqual(evaluate(data)["status"], "insufficient_truth")
        data["country"] = " "
        with self.assertRaises(ValueError):
            evaluate(data)

    def test_duplicates_and_leaks(self):
        for field in ("digest", "id", "group"):
            for index in (1, 40, 80):
                data = fixture()
                data["rows"][index][field] = data["rows"][0][field].upper()
                with self.assertRaises(ValueError):
                    evaluate(data)

    def test_invalid(self):
        for key, value in (("score", float("nan")), ("score", True), ("quality", 1.1),
                           ("source", "model"), ("independent", False), ("label", 1),
                           ("version", "v2"), ("country", "BG"), ("reviewer", "")):
            data = fixture()
            data["rows"][0][key] = value
            with self.assertRaises(ValueError):
                evaluate(data)

    def test_sampling(self):
        data = fixture()
        for row in data["rows"]:
            row.pop("label")
            row["split"] = "pool"
        data["per_stratum"] = 2
        out = evaluate(data)
        self.assertEqual(out["support"]["dev"]["negative"], 0)
        self.assertEqual(out["status"], "insufficient_truth")
        self.assertEqual(len(out["samples"]), 3)
        self.assertTrue(all(len(s["ids"]) == 2 for s in out["samples"]))
        data["rows"].reverse()
        self.assertEqual(out, evaluate(data))

    def test_missing_class(self):
        for label in (True, False):
            data = fixture()
            for row in data["rows"]:
                if row["split"] == "accept" and row["label"] == label:
                    row["label"] = None
            self.assertEqual(evaluate(data)["status"], "insufficient_truth")

    def test_holdout(self):
        data = fixture()
        for index, status in ((40, "accept_failed"), (80, "audit_failed")):
            changed = copy.deepcopy(data)
            changed["rows"][index]["score"] = .85
            out = evaluate(changed)
            self.assertEqual(out["status"], status)
            self.assertIsNone(out["recommendation"])
            self.assertEqual(out["evidence"]["dev"], evaluate(data)["evidence"]["dev"])
        data["rows"].pop()
        self.assertEqual(evaluate(data)["status"], "audit_pending")

    def test_confidence(self):
        self.assertAlmostEqual(lower(20, 20), .83887, places=4)
        self.assertLess(lower(19, 20), .8)
        self.assertEqual(lower(0, 0), 0)

    def test_withdraw(self):
        data = fixture()
        data["withdrawn"] = ["v2"]
        self.assertEqual(evaluate(data)["status"], "manual_review")
        data["withdrawn"].append("v1")
        out = evaluate(data)
        self.assertEqual(out["status"], "withdrawn")
        self.assertIsNone(out["recommendation"])
        self.assertNotIn("samples", out)
