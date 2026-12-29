import json
import unittest

from tools.tsr_p1_material import gaps, history, rank


class MaterialTests(unittest.TestCase):
    def setUp(self):
        self.items = [dict(material=n, shape="circle", sha256=n, semantic_verified=False)
                      for n in ("a", "b", "old_1957.png")]
        self.pools = {"circle": self.items}

    def test_history(self):
        target = dict(target_id="x", material="a", material_sha256="a")
        obj = dict(target, shape="circle", source_bbox=[1, 1, 49, 70])
        plan = dict(targets=[target, dict(target, material="b")], objects=[obj])
        rows = [dict(attempts=[dict(plan, passed=False), dict(plan, passed=True)])]
        stats = json.loads(json.dumps(history(iter(rows))))
        self.assertEqual(stats["a"]["strata"]["circle"]["medium"],
                         dict(attempts=2, rendered=2, passed=1))
        self.assertEqual(stats["b"]["passed"], 0)
        self.assertEqual(stats["b"]["strata"]["unknown"]["unknown"]["attempts"], 2)

    def test_quota(self):
        used = {"a": 3}
        goals = {"a": 3, "b": 5, "c": 0}
        self.assertEqual(gaps(goals, used), {"b": 5})
        for quota in ({}, {"a": 1}, {"old_1957.png": 1}):
            self.assertFalse(rank(self.pools, "circle", "x", {}, used, quota))
        self.assertEqual(rank(self.pools, "circle", "x", {}, used, goals), self.items[1:2])
        with self.assertRaises(ValueError):
            gaps({"a": -1}, used)

    def test_identity(self):
        before = json.dumps(self.pools)
        selected = rank(self.pools, "circle", "x", {}, {})
        self.assertEqual(before, json.dumps(self.pools))
        self.assertEqual(len(selected), 2)
        self.assertIs(selected[0], rank(self.pools, "circle", "x", {}, {}, limit=1)[0])
        self.assertFalse(rank(self.pools, "circle", "x", {}, {}, limit=0))
        self.items.append(dict(self.items[0], material="alias"))
        self.assertEqual(len(rank(self.pools, "circle", "x", {}, {})), 2)

    def test_weights(self):
        def wins(stats, used=None, quota=None, side=None):
            return sum(rank(self.pools, "circle", i, stats, used or {}, quota,
                            short_side=side)[0]["material"] == "a" for i in range(500))
        stats = {"a": dict(passed=90, rendered=100, strata={
            "circle": {"small": dict(passed=0, rendered=10)}})}
        self.assertGreater(wins(stats), 400)
        self.assertLess(wins(stats, side=30), wins(stats))
        self.assertLess(wins(stats, {"a": 100}), 80)
        self.assertGreater(wins({}, quota={"a": 100, "b": 1}), 330)
        self.assertEqual(wins({"a": dict(stats["a"], sha256="changed")}), wins({}))
