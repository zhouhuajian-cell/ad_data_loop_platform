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

    def test_multi_target_refine(self):
        raw=np.array([[.2,.1,.1],[.1,.21,.1],[.1,.19,.1]])
        self.assertEqual(recall.refine_classes(raw,["cone","post"],{"post"}),[1])
        self.assertEqual(recall.refine_classes(raw,["cone","post"],{"cone"}),[])
        self.assertIsNone(recall.supported_region(raw,raw[:,::-1],0))
        self.assertIsNone(recall.supported_region(raw,raw*.5,1))
        self.assertEqual(recall.supported_region(raw,raw,1)[0],1)
        for box in recall.road_windows(1920,1080):
            x,y,u,v=box
            self.assertTrue(0<=x<u<=1920 and 0<=y<v<=1080)

    def test_context_recheck(self):
        from types import SimpleNamespace
        from PIL import Image
        class Feature:
            def __matmul__(self,other):return self
            def cpu(self):return self
            def numpy(self):return next(scores)
        # First proposal passes both prompts, second fails the competing concept.
        scores=iter([np.array([[.3,.1],[.3,.1]]),np.array([[.21,.18],[.2,.21]])])
        m=SimpleNamespace(features=lambda images:Feature(),text=np.eye(2),concepts=np.eye(2))
        hits=[[],[],[dict(label="post")]]
        proposal=dict(label="post",box=[70,40,90,95],score=.5)
        recall.verify_context(m,[Image.new("RGB",(160,120))]*3,hits,
                              {(i,0):proposal for i in range(3)})
        self.assertEqual(hits[0][0]["scale"],"context")
        self.assertFalse(hits[0][0]["priority"])
        self.assertEqual(hits[1],[])
        self.assertEqual(len(hits[2]),1)

    def test_fine_pass_keeps_existing_target(self):
        from types import SimpleNamespace
        from PIL import Image
        class Features:
            def __init__(self,values):self.values=values
            def __matmul__(self,other):return self
            def cpu(self):return self
            def numpy(self):return self.values
        def encode(images):
            # Broad views nominate a second class but do not pass verification.
            calls.append(len(images))
            score=.12 if len(images)==7 else .20
            return Features(np.tile([.08,score,.10],(len(images),1)))
        calls=[]
        model=SimpleNamespace(names=["cone","post"],cfg={"labels":["cone","post"]},
                              features=encode,text=np.eye(3),concepts=np.eye(3))
        hits=[[dict(label="cone")]]
        recall.supplement(model,[Image.new("RGB",(320,180))],hits)
        self.assertEqual(calls,[7,5])
        self.assertEqual([x["label"] for x in hits[0]],["cone","post"])
        self.assertTrue(hits[0][1]["region"])
        self.assertFalse(hits[0][1]["priority"])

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
