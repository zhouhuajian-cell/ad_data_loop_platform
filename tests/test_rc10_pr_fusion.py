import unittest

from tools import rc10_pr_fusion as f


def hit(score, box=(0, 0, 10, 10)):
    return dict(scores={"tile": score}, detection=score, face_score=.5,
                surround_score=.5, box=box)


def row(hits, country="RO", truth=((0, 0, 10, 10),), ignore=()):
    return f.prepare(dict(country=country, labels=dict(front=truth, ignore=ignore)), hits)


class FusionTests(unittest.TestCase):
    def test_evidence(self):
        h = hit(.5)
        self.assertLess(f.confidence(h, f.Policy(isolated_tile=.5)), .5)
        h["scores"]["primary"] = .4
        self.assertGreater(f.confidence(h, f.Policy(isolated_tile=.5)), .5)
        h.update(face_score=1, surround_score=0)
        self.assertLess(f.confidence(h, f.Policy(support=0, face=1, surround=1)), .5)

    def test_ignore_duplicate_and_boundary(self):
        a = hit(.95, (0, 0, 5, 10))
        b = hit(.99, (12, 12, 14, 14))
        r = row([a, a, b], ignore=[(0, 0, 20, 20)])
        m = f.evaluate([r], f.Policy())
        self.assertEqual(m["image"], f.counts(1, 1, 1))
        self.assertEqual(m["box"], f.counts(1, 2, 1))

    def test_wrong_only(self):
        r = row([hit(.95, (10, 10, 20, 20))])
        self.assertEqual(f.evaluate([r], f.Policy())["image"], f.counts(0, 1, 1))

    def test_country_fallback(self):
        rows = [row([hit(.86)], code) for code in ("RO", "BR")]
        self.assertEqual(f.evaluate(rows, f.Policy(), True)["image"]["tp"], 1)
        self.assertEqual(f.evaluate(rows, f.Policy())["image"]["tp"], 0)

    def test_fit_rejects_duplicates_and_background(self):
        cal = [row([hit(.95), hit(.83)]), row([hit(.87)])]
        bg = [row([hit(.84)], truth=[])]
        policy = f.fit(cal, bg)
        m = f.evaluate(cal + bg, policy)
        self.assertEqual(m["box"], f.counts(2, 2, 2))
        self.assertIsNone(f.evaluate(bg, policy)["image"]["r"])

    def test_no_feasible_policy(self):
        with self.assertRaises(ValueError):
            f.fit([row([])], [])
