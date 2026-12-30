import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from collections import Counter
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import scene_language as language
import scene_search as search
import scene_lidar as lidar


class SceneP0(unittest.TestCase):
    def test_road_context(self):
        low = dict(road=.02, sidewalk=.15)
        for obs, expected in [([],False),([low]*2,False),([low]*4,True),
                              ([dict(low,lane_pair={"left":1})]*4,False)]:
            self.assertEqual(language.roadside_context({"context":{"road_observations":obs}}),expected)

    def test_sparse_depth_does_not_veto(self):
        group = [(i,dict(x_m=10*i,y_m=0)) for i in range(3)]
        with patch.object(lidar,"has_lidar",return_value=True), patch.object(lidar,"measure_frames",return_value=True):
            ok,_ = lidar.verify_crowd_3d({"sensor_source":True},{0:group,1:group},[0,1],4)
            self.assertTrue(ok)

    def test_shortlist_and_failure(self):
        plan=language.plan_scene("有人打伞")
        rows=[dict(id=str(i),payload=True,evidence=True,confirmed=True,video="v") for i in range(8)]
        judge=Mock()
        model=judge.rank_client.return_value
        model.contrast.side_effect=[[[i] for i in range(8)],[[i] for i in range(8,16)],RuntimeError()]
        counts=Counter()
        args=(rows,plan,judge,set(),set(),set(),counts,set())
        with patch.object(search.mining,"_record",return_value={"frames":[{}]*3}), \
             patch.object(language,"language_events",return_value=[{"observed_frames":[0,1,2]}]), \
             patch.object(search.ce,"read_matching_frame",return_value=np.zeros((4,4,3),np.uint8)):
            self.assertEqual(search.shortlist(*args),set("012"))
            self.assertEqual(search.shortlist(*args),set())
            self.assertEqual(counts["siglip_fallback"],1)


    def test_cached_scores_without_gpu(self):
        import os
        import tempfile
        plan=language.plan_scene("路面积水反光")
        rows=[dict(id=str(i),payload=True,evidence=True,confirmed=True,video="v") for i in range(8)]
        counts=Counter()
        args=(set(),set(),set(),counts,set())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,SCENE_HUB_SHA256="test"), \
             patch.object(lidar,"local_experiment",return_value=Path(tmp)), \
             patch.object(search.mining,"_record",return_value={"frames":[{}]*3}), \
             patch.object(language,"language_events",return_value=[{"observed_frames":[0,1,2]}]), \
             patch.object(search,"_score_pairs",return_value=list(range(8))) as score:
            self.assertEqual(search.shortlist(rows,plan,Mock(),*args),set("012"))
            self.assertEqual(search.shortlist(rows,plan,object(),*args),set("012"))
            score.assert_called_once()
            rows[0]["id"]="revised"
            self.assertEqual(search.shortlist(rows,plan,object(),*args),set())

    def test_cache_invalidation(self):
        import tempfile
        from copy import deepcopy
        clip=dict(source_hash="s",frames=[dict(source_sha256="image")],
                  tracks=[[dict(frame=0,box=[0,0,1,1],label="person")]])
        def project(c, frames, pose):
            c["_projected"]={0}
            c["tracks"][0][0]["range_m"]=15
            return True
        with tempfile.TemporaryDirectory() as tmp, patch.object(lidar,"local_experiment",return_value=Path(tmp)), \
             patch.object(lidar,"_measure",side_effect=project) as call:
            lidar.measure_frames(deepcopy(clip),[0],False)
            fresh=deepcopy(clip)
            lidar.measure_frames(fresh,[0],False)
            self.assertTrue(fresh["_range_cache_hit"])
            self.assertEqual(fresh["tracks"][0][0]["range_m"],15)
            clip["frames"][0]["source_sha256"]="new"
            lidar.measure_frames(clip,[0],False)
            self.assertEqual(call.call_count,2)

    def test_adaptive(self):
        for scores in ([.3]*12,[.3,.4,.2],[.1]*10+[float('nan')]):
            self.assertEqual(search.low_similarity(scores),set())
        self.assertEqual(search.low_similarity([.01*i for i in range(12)]),set(range(5)))

    def test_contact(self):
        import scene_pixel as pixel
        mask=np.zeros((360,640),np.uint8)
        mask[181:190,:]=2
        mask[181:190,320:]=1
        self.assertEqual(pixel.surface(mask,[.2,.1,.3,.5])['sidewalk'],1)
        self.assertEqual(pixel.surface(mask,[.7,.1,.8,.5])['road'],1)
        self.assertIsNone(pixel.surface(mask,[.7,.1,.8,1]))

    def test_map_tiles(self):
        import scene_pixel as pixel
        detector=Mock()
        detector.objects.return_value=[[],[dict(label='person',score=.9,box=[.4,.3,.6,.45])],[]]
        d,=pixel.pedestrian_tiles(np.zeros((720,1280,3),np.uint8),detector)
        self.assertAlmostEqual(d['box'][0],.46)
        self.assertAlmostEqual(d['box'][2],.54)
