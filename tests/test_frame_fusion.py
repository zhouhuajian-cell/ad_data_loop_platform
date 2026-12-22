from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_fusion import Fusion, overlap
from frame_index_rank import prioritize
from frame_screen import sample_project
import perception_visual as visual


class FusionTests(unittest.TestCase):
    def test_support_requires_matching_class_position_and_revision(self):
        hit = dict(label="sign",box=[.1,.2,.15,.25],score=.86)
        proof = dict(version=visual.VERSION,detections=[hit])
        self.assertEqual(visual.corroborate(proof,hit["box"],"sign"),hit)
        self.assertIsNone(visual.corroborate(proof,hit["box"],"car"))
        self.assertIsNone(visual.corroborate(proof,[.5,.6,.55,.65],"sign"))
        self.assertIsNone(visual.corroborate(dict(proof,version="old"),hit["box"],"sign"))

    def test_priority_does_not_resample_or_drop_tail(self):
        rows = [(str(i), '{"video_source":{"video_path":"x","timestamp":%s}}' % (i / 2))
                for i in range(11)]
        paths = prioritize(sample_project(rows), {"1":0,"4":1,"10":2}, window=4)
        self.assertEqual(list(paths), ["4","0","2","6","10","8"])

    def test_tile_coordinates(self):
        self.assertGreater(overlap([2,3,18,20], [3,3,19,19]), .7)
        self.assertEqual(overlap([2,3,18,20], [18,3,19,19]), 0)

    def test_visual_reranking_cannot_admit_low_similarity(self):
        class Scores:
            def __matmul__(self, ref): return self
            def cpu(self): return self
            def numpy(self): return np.array([.69, .76])

        engine = Fusion.__new__(Fusion)
        engine.matcher = SimpleNamespace(cfg={"similarity":.72,"confidence":.35},
                                         features=lambda batch: Scores(),reference=None)
        engine.reference = np.ones((2,1))
        engine.features = lambda batch:np.ones((len(batch),2,1))*.1
        engine.detect = lambda *_:[dict(box=[0,0,5,5],source="sahi")]
        row = [dict(box=[10,10,20,20],score=.76)]
        engine.merge(SimpleNamespace(crop=lambda b:b),row)
        self.assertEqual(row[0]["box"],[10,10,20,20])
