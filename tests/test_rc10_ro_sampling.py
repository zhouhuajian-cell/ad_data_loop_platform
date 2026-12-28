import unittest

from tools.rc10_ro_sampling import sample


class SamplingTest(unittest.TestCase):
    def setUp(self):
        self.paths = [f"/RO/20260916/Vin_device_2M/{batch}/{i}.jpg"
                      for batch in ("0916-1", "0916-10", "无用数据") for i in range(8)]
        self.rows = [dict(path=p, hits=[{"score": 1}]) for p in self.paths[::4]]

    def test_design(self):
        blind, design = sample(self.paths, self.rows, 3)
        self.assertEqual((blind, design), sample(self.paths[::-1], self.rows[::-1], 3))
        self.assertEqual(8, design["excluded"])
        self.assertEqual(10, len(blind))
        self.assertEqual(4, len(design["strata"]))
        self.assertEqual(16, sum(x["weight"] for x in design["by_id"].values()))
        for item in blind:
            self.assertEqual(set(item), {"id", "path"})
            self.assertNotIn("无用数据", item["path"])
            cell = design["by_id"][item["id"]]
            hit = item["path"] in self.paths[::4]
            self.assertEqual(hit, cell["candidate"])
            self.assertEqual(1 if hit else 0.5, cell["probability"])

    def test_invalid(self):
        for paths, rows in [(self.paths * 2, self.rows), (self.paths, self.rows * 2),
                            (self.paths[1:], self.rows), (self.paths, []),
                            (self.paths + ["/unknown"], self.rows),
                            (self.paths, [dict(path=self.paths[0], hits=[])])]:
            with self.assertRaises(ValueError):
                sample(paths, rows)
        with self.assertRaises(ValueError):
            sample(self.paths, self.rows, 0)
