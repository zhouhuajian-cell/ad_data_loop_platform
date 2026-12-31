from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import scene_review as review
import scene_benchmark as bench


class Capture:
    identity="fixture"
    def __init__(self):self.sizes=[]
    def vote(self,views,question,swap=False,**kwargs):
        self.sizes.append([im.size for im in views])
        return [.1,.8,.1] if swap else [.8,.1,.1]


class Benchmark(unittest.TestCase):
    def test_zoom_preserves_context_and_votes(self):
        images=[dict(source_sha256=str(i)) for i in range(3)]
        c=dict(revision="r",source_hash="src",frames=images)
        e=dict(uid="c",evidence_revision="r",source_hash="src",trigger=[0,2],start=0,end=2,
               keyframe=1,semantic=True,code="custom",marks={1:[dict(box=[.42,.44,.47,.56])]})
        j=Capture()
        with patch("clip_evidence.read_matching_frame",return_value=np.zeros((720,1280,3),np.uint8)):
            result=review.review_event({"c":c},e,j,"有人打伞",zoom=True)
            self.assertEqual(j.sizes[0],j.sizes[1])
            self.assertEqual(j.sizes[0][0],(448,252))
            self.assertEqual(j.sizes[0][-1],(448,252))
            self.assertGreater(j.sizes[0][1][0],448)
            self.assertTrue(result["zoomed"])
            self.assertEqual(result["vote"],"support")
            self.assertFalse(review.review_event({"c":c},e,j,"有人过马路",zoom=True)["zoomed"])
            e["marks"]={}
            self.assertFalse(review.review_event({"c":c},e,j,"有人打伞",zoom=True)["zoomed"])

    def test_corrupt_box(self):
        with self.assertRaises(ValueError):
            review.target_view(dict(source_sha256="x"),[dict(box=[-.2,0,.5,1])])

    def test_yield_to_production(self):
        with patch("scene_benchmark.Path.exists",return_value=False):
            with self.assertRaises(bench.adapter.GpuBusy):
                bench.review_all(None,[dict(key="u",category=3,candidate=True)],{},available=lambda:False)

    def test_incremental_features(self):
        import tempfile,scene_vector_cache as vectors
        class Model:
            def __init__(self):
                self.image_count=0
                self.text_count=0
            def texts(self,inputs):
                self.text_count+=len(inputs)
                return [[1,0]]*len(inputs)
            def vectors(self,inputs):
                self.image_count+=len(inputs)
                return [[1,0]]*len(inputs)
        with tempfile.TemporaryDirectory() as d:
            model=Model()
            pair=[("x",[dict(source_sha256="first"),dict(source_sha256="second")])]
            def score(prompt,pin="v1"):
                return vectors.score(Path(d),pin,pair,prompt,model,lambda f:np.zeros((5,5,3),np.uint8))
            self.assertEqual(score("rain"),[1])
            score("rain")
            score("wet")
            self.assertEqual((model.image_count,model.text_count),(2,2))
            pair[0][1][0]["source_sha256"]="changed"
            score("rain")
            self.assertEqual(model.image_count,3)
            score("rain","v2")
            self.assertEqual((model.image_count,model.text_count),(5,3))
            self.assertEqual(vectors.score(Path(d),"v1",pair,"rain",None,None),[1])
            with self.assertRaises(FileNotFoundError):
                vectors.score(Path(d),"v1",pair,"other",None,None)
