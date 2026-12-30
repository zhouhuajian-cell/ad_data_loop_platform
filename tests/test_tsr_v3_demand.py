"""Tests do not require GPU, torch, or archive access."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from tsr_v3_demand import events, illumination, scale


class DemandTests(unittest.TestCase):
    a = [0, 0, 40, 40]
    b = [50, 50, 110, 110]

    def test_one_to_one_and_rejection(self):
        result = list(events([(self.a, "Ban_Stop"), (self.b, "Other")], [],
                             [(self.a, .95), ([1, 1, 41, 41], .91)], ["Hard_recog", "Ban_Stop"]))
        self.assertEqual([r[0] for r in result], ["false_positive", "abstain", "miss"])
        self.assertEqual(result[1][3], "Other")

    def test_ignore_and_wrong_label(self):
        result = list(events([(self.a, "Warning_Child")], [self.b],
                             [(self.a, .95), (self.b, .94)], ["Warning_SideWalk", "Other"]))
        self.assertEqual(result, [("wrong", "Warning_Child", "medium", "Warning_SideWalk", self.a)])

    def test_sizes_and_light(self):
        self.assertEqual([scale([0, 0, n, n]) for n in (23, 24, 47, 48)],
                         ["small", "medium", "medium", "near"])
        self.assertEqual([illumination(y) for y in (64, 65, 154, 155)],
                         ["dark", "normal", "normal", "bright"])

    def test_correct_and_alignment(self):
        self.assertEqual(list(events([(self.b, "Other")], [], [(self.b, .9)], ["Other"]))[0][0], "correct")
        with self.assertRaises(ValueError):
            list(events([], [], [(self.a, .95)], []))
        with self.assertRaises(ValueError):
            list(events([], [], [(self.a, .94), (self.a, .98)], ["Other", "Other"]))


if __name__ == "__main__":
    unittest.main()
