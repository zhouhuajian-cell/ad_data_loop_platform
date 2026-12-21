import json
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_recall as recall


class Retrieval(unittest.TestCase):
    def test_split(self):
        data = json.loads(Path(__file__).with_name("frame_recall_truth.json").read_bytes())
        ids = []
        for part in data["splits"].values():
            ids.extend(part["ids"])
            for positives, ignored, *_ in part["truth"].values():
                self.assertFalse(set(positives).intersection(ignored))
                self.assertTrue(set(positives + ignored) <= set(range(len(part["ids"]))))
        self.assertEqual(len(ids), 816)
        self.assertEqual(len(set(ids)), len(ids))

    def test_consensus(self):
        primary = np.array([[.2, .1]] * 4)
        other = primary.copy()
        other[1] = [.1, .2]
        scores = np.array([.64, .64, .59, .61])
        mask = np.zeros(4, dtype=bool)
        self.assertEqual(recall.select(scores, primary, other, mask, 0, .72, True).tolist(),
                         [True, False, False, False])
        self.assertFalse(recall.select(scores, primary, other, mask, None, .72, True).any())


if __name__ == "__main__":
    unittest.main()
