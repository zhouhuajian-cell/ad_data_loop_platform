import unittest

from tools.ro_sim_audit import audit, stage


def box(size=24, usable=False, offset=0):
    return dict(box=[offset, 0, offset + size, size], usable=usable)


class AuditTest(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.items = {}

    def add(self, second, *boxes, camera="a", folder="test"):
        key = str(len(self.rows))
        self.rows.append(dict(id=key, camera=camera, path=f"/{folder}/{key}",
                              captured_at=f"2026-01-01T00:00:{second:02d}Z",
                              image_sha256=key))
        self.items[key] = dict(image_sha256=key, width=200, height=100, boxes=boxes)

    def test_gates(self):
        self.assertEqual(stage(box(23)), 0)
        for width, expected in [(84, 1), (85, 2), (118, 2), (119, 1)]:
            self.assertEqual(stage(dict(box=[0, 0, width, 100], usable=False)), expected)
        self.add(0, box(22), box(), box(24, True))
        self.assertEqual(audit(self.rows, self.items)["totals"],
                         dict(boxes=3, usable=1, usable_boxes=1))

    def test_many_to_many(self):
        self.add(1, box(23), box(), box())
        self.add(0, box(24, True), box(25, True))
        self.add(2, box(24, True))
        self.add(3, box(21))
        result = audit(self.rows, self.items)["rejected"]
        self.assertEqual(result["shape"]["matched"], 1)
        self.assertEqual(result["small"]["matched"], 1)
        self.assertEqual(result["all"]["distinct_targets"], 2)

    def test_source_and_focus(self):
        self.add(0, box(22), box(offset=100))
        self.add(1, box(24, True, 100), camera="b")
        self.add(1, box(24, True, 100), folder="other")
        self.add(2, box(24, True, 100))
        self.assertEqual(audit(self.rows, self.items)["rejected"]["all"]["none"], 1)
        self.add(1, box(24, True), box(offset=100))
        self.assertEqual(audit(self.rows, self.items)["rejected"]["all"]["time_only"], 1)

    def test_fixed_anchor(self):
        for t in [2, 0, 1]:
            self.add(t, box())
        result = audit(self.rows, self.items)["rejected"]["shape"]
        self.assertEqual((result["none"], result["none_groups"]), (3, 2))

    def test_bad_join(self):
        self.add(0, box())
        self.items["0"]["image_sha256"] = "other"
        with self.assertRaises(ValueError):
            audit(self.rows, self.items)
