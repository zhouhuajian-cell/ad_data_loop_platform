import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_screen import IndexedPath
from frame_context import SceneRank, check_grasp, grasp_scores, rerank
from frame_recall import scene_features
from frame_zero_shot import bind_related
from frame_supplement import lateral_pose, verify_pose


class Context(unittest.TestCase):
    def test_index_rerank_never_adds_candidates(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "index.faiss"
            header = struct.pack("<4siq21xQ", b"IxFI", 2, 2, 4)
            file.write_bytes(header + struct.pack("<4f", 1.,0.,0.,1.))
            rank = SceneRank(file, np.array([[1.,0.],[.9,0.],[0.,1.]]))
            paths = [IndexedPath(str(i)) for i in (1,0,3,0)]
            for p in paths:
                p.vector_id = int(p)
            rows = [[dict(score=.8,rank_score=.6)] for _ in range(3)] + [[]]
            meta = [dict(path=p) for p in paths]
            self.assertEqual(rank.apply(meta,rows),2)
            self.assertGreater(rows[1][0]["rank_score"], rows[0][0]["rank_score"])
            self.assertEqual(rows[0][0]["score"], .8)
            self.assertEqual(rows[2][0]["rank_score"], .6)
            self.assertFalse(rows[3])
            m = SimpleNamespace(cfg={"reference_label":"参考图相似区域"}, cls=0,
                                names=["cone"], scene_rank=rank)
            status = {}
            rerank(m, meta, rows, status)
            self.assertEqual(status["scene_ranked"],2)
            file.write_bytes(header)
            with self.assertRaises(ValueError):
                rank.apply(meta,rows)

    def test_subject_and_related_object_must_be_local(self):
        boxes = [[5,5,15,30,.8,0],[3,2,17,8,.7,2],[70,5,80,30,.9,1]]
        hits = [dict(box=[0,0,50,70],region=True),dict(box=[120,0,170,70],region=True)]
        found = bind_related(hits, boxes, 2, 2, "holding")
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]["related_box"],[6,4,34,16])
        self.assertFalse(bind_related(hits,boxes[:1],2,2,"holding"))
        self.assertFalse(bind_related(hits,[[5,5,15,30,.8,1],boxes[1]],2,2,"holding"))

    def test_shade_is_not_required_to_look_like_rain(self):
        scores = np.array([[.1,.1,.2,.1,.14,.12,.13,.1,.1],
                           [.1,.1,.2,.1,.14,.22,.13,.1,.1],
                           [.1,.1,.2,.1,.14,.12,.13,.25,.1]])
        self.assertEqual((grasp_scores(scores, np.eye(9)) > 0).tolist(), [True,False,False])

    def test_grasp_competes_with_fixed_object(self):
        import torch
        encoder = Mock(return_value=torch.tensor([[.1,.12,.18,.14],[.16,.15,.10,.11]]))
        m = SimpleNamespace(parent=SimpleNamespace(features=encoder),grasp_bank=np.eye(4))
        a = dict(subject_box=[0,0,30,50],related_box=[0,0,30,20],score=.8)
        b = dict(subject_box=[40,0,70,50],related_box=[40,0,70,20],score=.9)
        found = check_grasp(m,Image.new("RGB",(80,60)),[a,a,b])
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]["subject_box"],b["subject_box"])
        self.assertGreater(found[0]["grasp_margin"],0)
        self.assertEqual(len(encoder.call_args.args[0]),2)

    def test_pose_conflict(self):
        im = Image.new("RGB",(180,120))
        hit = dict(priority=True,box=[10,10,110,45])
        self.assertFalse(lateral_pose("a bike excluding fallen bicycles"))
        for description in ("a toppled crate","a truck on its side","an overturned van"):
            self.assertTrue(lateral_pose(description))
            verifier = Mock()
            verifier.verify.side_effect = [.14,.88]
            self.assertIsNone(verify_pose(im,hit,"object",description,verifier))
            self.assertEqual(verify_pose(im,hit,"object",description,verifier)["pose_support"],.88)

    def test_batch_preserves_frame_boundaries(self):
        import torch
        images = [Image.new("RGB",(90,60),(i,2,3)) for i in range(7)]
        enc = Mock(side_effect=lambda crops: torch.tensor([[im.getpixel((0,0))[0]] for im in crops]))
        m = SimpleNamespace(parent=SimpleNamespace(features=enc))
        bank = scene_features(m,images,[[],[],[{}],[],[],[],[]])
        self.assertEqual(enc.call_count,4)
        self.assertNotIn(2,bank)
        for i,vec in bank.items():
            self.assertEqual(vec.tolist(),[[i]]*7)

class IndexedCondition(unittest.TestCase):
    def test_background_route_and_fallback(self):
        from frame_index_rank import prioritize_conditions
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "index.faiss"
            file.write_bytes(struct.pack("<4siq21xQ", b"IxFI", 2, 4, 8) +
                             struct.pack("<8f", 0.,0.,.5,.5,0.,1.,1.,0.))
            rows = [IndexedPath(str(i)) for i in (0,9,1,2,3,1)]
            for p in rows:
                p.vector_id = int(p)
            status = {}
            iterator = prioritize_conditions(rows,file,np.eye(2),status,window=5)
            head = [next(iterator) for _ in range(5)]
            self.assertEqual(head,["3","9","2","1","0"])
            file.write_bytes(b"truncated")
            self.assertEqual(list(iterator),["1"])
            self.assertIn("condition_fallback",status)
            self.assertEqual(status["condition_ranked"],4)
            self.assertEqual(list(prioritize_conditions(rows,file,np.eye(2),{})),rows)
