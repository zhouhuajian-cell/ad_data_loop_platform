from unittest import TestCase
from tools.ro_square_qc import classify, cohort, evidence


class SquareQC(TestCase):
    def test_thresholds(self):
        empty = evidence([])
        good = evidence([dict(conf=0.35, iou=0.5), dict(conf=0.99, iou=0.1)])
        self.assertEqual(good["match"]["conf"], 0.35)
        self.assertEqual(good["top"]["conf"], 0.99)
        pair = {k: dict(prod=empty, low=empty) for k in ("crop", "full")}
        self.assertEqual(classify(pair), "none")
        pair["full"]["low"] = evidence([dict(conf=0.7, iou=0.49)])
        self.assertEqual(classify(pair), "localization")
        pair["full"]["low"] = evidence([dict(conf=0.01, iou=0.5)])
        self.assertEqual(classify(pair), "low_score")
        pair["full"]["prod"] = good
        self.assertEqual(classify(pair), "rescue")
        pair["crop"]["prod"] = good
        self.assertEqual(classify(pair), "crop")
        pair["crop"]["prod"] = dict(error="failure")
        self.assertEqual(classify(pair), "error")

    def test_identity(self):
        source = [
            dict(primary=True, shape="square", index=i, sha=str(i), box=[1, 2, 3, 4])
            for i in range(50)
        ]
        trials = [
            dict(r, stage="jpeg", attempt=i, asset=name)
            for r in source
            for i, name in enumerate(["ro_road_sign_f06.png", "a", "b", "c", "d"])
        ]
        self.assertEqual(len(cohort(source, trials)), 250)
        with self.assertRaises(ValueError):
            cohort(source, trials[:-1] + [trials[0]])
        trials[0]["sha"] = "bad"
        with self.assertRaises(ValueError):
            cohort(source, trials)
