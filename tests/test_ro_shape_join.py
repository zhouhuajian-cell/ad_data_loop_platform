import unittest
from tools.ro_shape_join import join


class JoinTest(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(sha="a", group=1, boxes=[[1,2,3,4], [5,6,7,8]])]
        self.fits = [dict(sha="a", group=1, box=b, std_shape="unknown",
                          shape="unknown", loose="square") for b in self.rows[0]["boxes"]]
        self.trials = [dict(sha="a", box=f["box"], shape=s, status="unchecked",
                            stage="pixel" if s == "square" else "source", reason="model_unavailable")
                       for f in self.fits for s in ("circle","square","triangle")]

    def test_dedup_and_ambiguity(self):
        self.trials[0]["stage"] = "pixel"
        r = join(self.rows, self.fits, self.trials[::-1])
        self.assertEqual(r["loose"]["pixel"], dict(boxes=2,frames=1,groups=1))
        self.assertEqual(r["loose"]["unique"]["boxes"], 1)
        self.assertEqual(r["shape"]["pixel"]["frames"], 0)

    def test_wrong_shape(self):
        for f in self.fits:
            f["loose"] = "circle"
        self.assertEqual(join(self.rows,self.fits,self.trials)["loose"]["pixel"]["frames"], 0)

    def test_partial_and_duplicate(self):
        for trials in [self.trials[:-1], self.trials + self.trials[:1]]:
            with self.assertRaises(ValueError):
                join(self.rows,self.fits,trials)
