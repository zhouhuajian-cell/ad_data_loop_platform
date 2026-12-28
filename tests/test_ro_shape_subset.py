"""Synthetic fixtures only. Run from the repository root."""
import sys
import unittest
from unittest.mock import patch

from tools import ro_sim_audit

with patch.dict(sys.modules, ro_sim_audit=ro_sim_audit):
    from tools.ro_shape_subset import subset


def box(x=0, w=26, h=26, usable=False):
    return dict(box=[x, 0, x+w, h], usable=usable)


class ShapeSubsetTest(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.items = {}

    def add(self, key, time, *boxes, camera="a", parent="/a/c", width=500, sha=None):
        sha = sha or key
        self.rows.append(dict(id=key, camera=camera, path=f"{parent}/{key}",
                              captured_at=f"2026-01-01T00:00:{time}Z", image_sha256=sha))
        self.items[key] = dict(width=width, height=200, boxes=boxes or [box()], image_sha256=sha)

    def groups(self, *blind):
        return [[r["sha"] for r in g] for g in subset(self.rows, self.items, set(blind))]

    def test_geometry_and_neighbors(self):
        boxes = [box(w=24, h=24), box(w=85, h=100), box(w=118, h=100),
                 box(w=23, h=23), box(w=84, h=100), box(w=119, h=100)]
        self.add("a", "01", *boxes)
        self.add("b", "02", *boxes[3:])
        [[row]] = subset(self.rows, self.items, set())
        self.assertEqual(row["boxes"], [b["box"] for b in boxes[:3]])
        self.assertEqual(row["all_boxes"], [b["box"] for b in boxes])

    def test_pass_excludes_both_endpoints_even_without_overlap(self):
        self.add("pass", "02", box(200), box(300, usable=True))
        for t in ("00.999", "01", "03", "03.001"):
            self.add(t, t)
        self.assertEqual(self.groups(), [["00.999"], ["03.001"]])

    def test_source_partition(self):
        self.add("a", "01", box(usable=True))
        self.add("b", "01", camera="b")
        self.add("c", "01", parent="/b/c")
        self.add("d", "01", width=501)
        self.assertEqual(self.groups(), [["b"], ["c"], ["d"]])

    def test_first_anchor_and_exact_iou(self):
        self.add("c", "02.001", box(14))
        self.add("b", "02", box(200), box(14))  # 12 / 40
        self.add("a", "01", box())
        self.add("d", "02.002", box(29))
        self.assertEqual(self.groups(), [["a", "b"], ["c"], ["d"]])

    def test_tie_and_whole_group_exclusion(self):
        self.add("b", "01", box(100))
        self.add("a", "01")
        self.add("c", "02", box(100), box())
        self.add("d", "06", sha="c")
        self.assertEqual(self.groups(), [["a", "c"], ["b"], ["c"]])
        [[row]] = subset(self.rows, self.items, {"c"})
        self.assertEqual((row["group"], row["sha"]), (1, "b"))

    def test_invalid_identity(self):
        self.add("a", "01")
        self.items["a"]["image_sha256"] = "wrong"
        with self.assertRaises(ValueError):
            self.groups()
