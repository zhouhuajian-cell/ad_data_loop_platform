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

    def test_camera_ego_flow_crossing_and_congestion(self):
        import cv2
        import scene_ego_flow as ego_flow
        rng = np.random.RandomState(42)
        base = np.zeros((360, 640, 3), dtype=np.uint8)
        for _ in range(180):
            x, y = int(rng.randint(40, 600)), int(rng.randint(25, 330))
            c = int(rng.randint(90, 245))
            cv2.circle(base, (x, y), int(rng.randint(2, 5)), (c, c, c), -1)

        def shift_img(dx_px, zoom=1.0):
            M = np.array([[zoom, 0, dx_px + (1 - zoom) * 320.0],
                          [0, zoom, (1 - zoom) * 151.2]], dtype=np.float32)
            return cv2.warpAffine(base, M, (640, 360), borderMode=cv2.BORDER_REFLECT)

        # Case 1: Camera pans right (+14px, +28px on 640w = +0.04375 normalized), stationary pedestrian moves identically with background -> REJECT
        pan_imgs = {"0": base, "1": shift_img(14), "2": shift_img(28)}
        frames_meta = [dict(readable=True, source_sha256=str(i)) for i in range(3)]
        pan_clip = dict(
            frames=frames_meta,
            tracks=[[
                dict(frame=0, label="person", box=[0.42, 0.38, 0.48, 0.68]),
                dict(frame=1, label="person", box=[0.442, 0.38, 0.502, 0.68]),
                dict(frame=2, label="person", box=[0.464, 0.38, 0.524, 0.68]),
            ]],
        )
        with patch.object(ego_flow.ce, "read_matching_frame", side_effect=lambda f: pan_imgs[f["source_sha256"]]):
            self.assertFalse(ego_flow.verify_camera_crossing(pan_clip, [0], [0, 1, 2]))

        # Case 2: Stationary background, pedestrian genuinely crosses (+0.075 normalized) -> ACCEPT
        stay_imgs = {"0": base, "1": base, "2": base}
        cross_clip = dict(
            frames=frames_meta,
            tracks=[[
                dict(frame=0, label="person", box=[0.40, 0.38, 0.46, 0.68]),
                dict(frame=1, label="person", box=[0.438, 0.38, 0.498, 0.68]),
                dict(frame=2, label="person", box=[0.476, 0.38, 0.536, 0.68]),
            ]],
        )
        with patch.object(ego_flow.ce, "read_matching_frame", side_effect=lambda f: stay_imgs[f["source_sha256"]]):
            self.assertTrue(ego_flow.verify_camera_crossing(cross_clip, [0], [0, 1, 2]))

        # Case 3: Congestion - fast outward radial expansion (zoom 1.24 in 0.25s -> cruising highway) -> REJECT; stationary/slow -> ACCEPT
        vehs = [(k, dict(frame=0, label="car", box=[0.28 + 0.14 * k, 0.45, 0.38 + 0.14 * k, 0.62])) for k in range(3)]
        fg = {i: vehs for i in range(6)}
        f6 = [dict(readable=True, source_sha256=str(i)) for i in range(6)]
        fast_imgs = {str(i): shift_img(0, zoom=1.0 + 0.045 * i) for i in range(6)}
        slow_imgs = {str(i): shift_img(0, zoom=1.0 + 0.002 * i) for i in range(6)}
        cong_clip = dict(frames=f6, tracks=[], times=[0.05 * i for i in range(6)])
        with patch.object(ego_flow.ce, "read_matching_frame", side_effect=lambda f: fast_imgs[f["source_sha256"]]):
            self.assertFalse(ego_flow.verify_camera_congestion(cong_clip, fg, list(range(6))))
        with patch.object(ego_flow.ce, "read_matching_frame", side_effect=lambda f: slow_imgs[f["source_sha256"]]):
            self.assertTrue(ego_flow.verify_camera_congestion(cong_clip, fg, list(range(6))))

    def test_gimbal_flipped_pose_and_3d_crossing(self):
        import math
        import tempfile
        # Simulate roll≈pi reflected Euler yaw (raw yaw = pi - 0.60 = 2.5416) while ego drives along true heading 0.60 rad at 14 m/s.
        true_yaw = 0.60
        raw_yaw = math.pi - true_yaw
        with tempfile.TemporaryDirectory() as tmp:
            xp = Path(tmp) / "pose.xml"
            xp.write_text(
                f"<Root><CaptureInfo><EgoPoseParam validFlag='1'>"
                f"<wx>10.0</wx><wy>20.0</wy><wz>0.0</wz><roll>3.12</roll><pitch>-3.13</pitch><yaw>{raw_yaw}</yaw>"
                f"</EgoPoseParam></CaptureInfo></Root>",
                encoding="utf-8",
            )
            pose = lidar._read_ego_pose(xp)
            self.assertIsNotNone(pose)
            self.assertAlmostEqual(pose[3], true_yaw, places=5)

        # Even if raw yaw had drift, _refine_poses_heading locks onto trajectory atan2(dwy, dwx)
        cy, sy = math.cos(true_yaw), math.sin(true_yaw)
        poses = {i: (float(i) * 0.5, (14.0 * 0.5 * i * cy, 14.0 * 0.5 * i * sy, 0.0, -0.4)) for i in range(4)}
        lidar._refine_poses_heading(poses)
        for i in range(4):
            self.assertAlmostEqual(poses[i][1][3], true_yaw, places=5)

        # Fast motorcycle moving 11 m/s along road -> REJECTED by verify_crossing_3d
        moto_obs = [
            dict(frame=i, x_m=15.0 + 5.5 * i, y_m=1.2 + 0.3 * i, range_m=15.0 + 5.5 * i,
                 world_xy=(11.0 * 0.5 * i, 0.3 * i), ego_yaw=0.0, obs_ts=0.5 * i)
            for i in range(4)
        ]
        moto_clip = dict(context={"lidar_events": {"ego_speed_mps": [2.0] * 4}}, tracks=[moto_obs])
        self.assertFalse(lidar.verify_crossing_3d(moto_clip, [0], [0, 1, 2, 3])[0])

        # Genuine crossing pedestrian at 1.4 m/s lateral -> ACCEPTED by verify_crossing_3d
        ped_obs = [
            dict(frame=i, x_m=14.0, y_m=-1.5 + 0.7 * i, range_m=14.1,
                 world_xy=(14.0, -1.5 + 0.7 * i), ego_yaw=0.0, obs_ts=0.5 * i)
            for i in range(4)
        ]
        ped_clip = dict(context={"lidar_events": {"ego_speed_mps": [2.0] * 4}}, tracks=[ped_obs])
        ok, note = lidar.verify_crossing_3d(ped_clip, [0], [0, 1, 2, 3])
        self.assertTrue(ok)
        self.assertIn("lateral road crossing", note)

    def test_default_fifth_frame_closeup_preserves_context(self):
        import scene_review as review
        sizes = []
        class Judge:
            identity = "fixture"
            def vote(self, views, q, swap=False, **kw):
                sizes.append([im.size for im in views])
                return [.1, .8, .1] if swap else [.8, .1, .1]
        images = [dict(source_sha256=str(i)) for i in range(5)]
        c = dict(revision="r", source_hash="src", frames=images)
        e = dict(uid="c", evidence_revision="r", source_hash="src", trigger=[0, 4], start=0, end=4,
                 keyframe=2, semantic=True, code="semantic_probe",
                 marks={2: [dict(box=[.42, .44, .47, .56], track=1)]})
        with patch("clip_evidence.read_matching_frame", return_value=np.zeros((720, 1280, 3), np.uint8)):
            res_umb = review.review_event({"c": c}, e, Judge(), "有人打伞")
            self.assertTrue(res_umb["zoomed"])
            # 4 chronological frames + 1 appended high-res closeup = 5 views total
            self.assertEqual(len(sizes[0]), 5)
            # Crowd query must NOT crop away street context by default
            sizes.clear()
            res_crowd = review.review_event({"c": c}, e, Judge(), "很多人集中在一起")
            self.assertFalse(res_crowd["zoomed"])
            self.assertEqual(len(sizes[0]), 5)

    def test_prewarm_project_serves_production_shortlist(self):
        import os
        import tempfile
        import scene_vector_cache as vc
        class FakeSiglip:
            def texts(self, xs):
                return np.tile(np.array([[1.0, 0.0]], dtype=np.float32), (len(xs), 1))
            def vectors(self, ims):
                out = []
                for idx, im in enumerate(ims):
                    v = float(np.asarray(im)[0, 0, 0]) / 255.0
                    out.append([v, 1.0 - v])
                return np.asarray(out, dtype=np.float32)
        plan = language.plan_scene("有人打伞")
        prompts = [g.split(" (")[0] for _, g in language.SEMANTIC_GLOSS]
        frames_by_uid = {
            str(i): [dict(source_sha256=f"sha-{i}-a", val=i * 25, readable=True),
                     dict(source_sha256=f"sha-{i}-b", val=i * 25, readable=True),
                     dict(source_sha256=f"sha-{i}-c", val=i * 25, readable=True)]
            for i in range(10)
        }
        rows = [dict(id=str(i), payload=True, evidence=True, confirmed=True, video="v") for i in range(10)]
        read_fn = lambda f: np.full((8, 8, 3), int(f["val"]), dtype=np.uint8)
        with tempfile.TemporaryDirectory() as tmp:
            stats = vc.prewarm_project(Path(tmp), "pin-1", prompts, list(frames_by_uid.values()), FakeSiglip(), read_fn)
            self.assertGreater(stats["encoded"], 0)
            stats2 = vc.prewarm_project(Path(tmp), "pin-1", prompts, list(frames_by_uid.values()), FakeSiglip(), read_fn)
            self.assertEqual(stats2["encoded"], 0)
            counts = Counter()
            with patch.dict(os.environ, SCENE_HUB_SHA256="pin-1"), \
                 patch.object(lidar, "local_experiment", return_value=Path(tmp)), \
                 patch.object(search.mining, "_record", side_effect=lambda r: {"frames": frames_by_uid[r["id"]]}), \
                 patch.object(language, "language_events", return_value=[{"observed_frames": [0, 1, 2]}]), \
                 patch.object(search.ce, "read_matching_frame", side_effect=read_fn):
                skipped = search.shortlist(rows, plan, object(), set(), set(), set(), counts, set())
                self.assertEqual(counts["siglip_scored"], 10)
                self.assertEqual(counts["siglip_fallback"], 0)
                self.assertTrue(skipped.issubset({"0", "1", "2", "3", "4"}))
                self.assertTrue(len(skipped) >= 3)
