import unittest
import numpy as np
from eval_frame_feedback import parts, counts
from frame_feedback import feedback, fuse_reference, semantic_score
from frame_spatial import supported, lateral


class FrameFeedback(unittest.TestCase):
    def test_no_reference_leak(self):
        old = parts("frame_recall_truth.json")
        new = parts("frame_retrieval_review.json")
        ids = [i for part in list(old.values())+list(new.values()) for i in part["ids"]]
        self.assertEqual(len(ids), 1216)
        self.assertEqual(len(ids), len(set(ids)))
        for part in new.values():
            for yes, skip in part["truth"].values():
                self.assertFalse(set(yes) & set(skip))
                self.assertTrue(set(yes+skip) <= set(range(len(part["ids"]))))

    def test_feedback(self):
        x = np.repeat(np.eye(2), 6, axis=0)
        y = np.repeat([0, 1], 6)
        s, cutoff = feedback(x, y, np.eye(2))
        self.assertLess(s[0], cutoff)
        self.assertGreaterEqual(s[1], cutoff)
        with self.assertRaises(ValueError):
            feedback(x, y*0, np.eye(2))
        self.assertEqual(counts(fuse_reference([.9,.45,.3,.4],.8,[0,1,1,0]), [[0,1],[3]]), (2,0,0))

    def test_invalid_calibration(self):
        with self.assertRaises(ValueError):
            semantic_score(np.eye(2), [[1,0]], [[0,1]], np.ones((3,2)))

    def test_ground_contact(self):
        person = np.zeros((60,60), bool)
        person[10:40,20:30] = True
        surface = np.zeros_like(person)
        surface[48:,:] = True
        self.assertFalse(supported(person, surface))
        surface[40:,:] = True
        self.assertEqual(supported(person,surface), [[20,10,30,40]])
        self.assertFalse(lateral(person))
        self.assertTrue(lateral(person.T))


if __name__ == "__main__":
    unittest.main()
