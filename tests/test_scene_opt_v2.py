import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import unittest
from collections import Counter
from unittest.mock import Mock, patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import scene_clip_sq8 as clip_sq8
import scene_diversity as diversity
import scene_ego_flow as ego_flow
import scene_language as language
import scene_lidar as lidar
import scene_mining as mining
import scene_review as review
import scene_search as search
import scene_two_pass as two_pass


class SceneOptV2Tests(unittest.TestCase):
    def test_global_sq8_ranking_and_monotonic_two_phase_cursor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "vec_cache"
            db = sqlite3.connect(root / "clips.db")
            db.executescript("""
                CREATE TABLE clips(id TEXT PRIMARY KEY, project TEXT, src_hash TEXT, video TEXT, active INT);
                CREATE TABLE evidence_records(id TEXT, source_hash TEXT, evidence BLOB, context BLOB, policy TEXT, confirmed TEXT);
                CREATE TABLE detail(id TEXT PRIMARY KEY, payload BLOB);
            """)
            # Create 20 clips; clip "c17" has bright pixel intensity matching umbrella text direction [1, 0, ...]
            frames_store = {}
            for i in range(20):
                uid = f"c{i:02d}"
                val = 245 if i == 17 else (15 + i * 3)
                sha_a, sha_b, sha_c = f"sha-{i}-a", f"sha-{i}-b", f"sha-{i}-c"
                frames_store[sha_a] = np.full((16, 16, 3), val, dtype=np.uint8)
                frames_store[sha_b] = np.full((16, 16, 3), val, dtype=np.uint8)
                frames_store[sha_c] = np.full((16, 16, 3), val, dtype=np.uint8)
                f_list = [
                    dict(index=0, path=f"/fake/{uid}_0.jpg", source_sha256=sha_a, readable=True, objects=[]),
                    dict(index=1, path=f"/fake/{uid}_1.jpg", source_sha256=sha_b, readable=True, objects=[]),
                    dict(index=2, path=f"/fake/{uid}_2.jpg", source_sha256=sha_c, readable=True, objects=[]),
                ]
                ev = mining._pack({"detection": {"frames": f_list}})
                payload = mining._pack({"frame_paths": [f["path"] for f in f_list]})
                db.execute("INSERT INTO clips VALUES(?,?,?,?,1)", (uid, "projA", f"h{i}", f"vid{i}"))
                db.execute("INSERT INTO evidence_records VALUES(?,?,?,?,?,?)", (uid, f"h{i}", ev, None, "v1", '{"time":["白天"]}'))
                db.execute("INSERT INTO detail VALUES(?,?)", (uid, payload))
            db.commit()
            db.close()

            class FakeEncoder:
                def texts(self, prompts):
                    v = np.zeros((len(prompts), 8), dtype=np.float32)
                    v[:, 0] = 1.0
                    return v

                def vectors(self, ims):
                    out = np.zeros((len(ims), 8), dtype=np.float32)
                    for k, im in enumerate(ims):
                        x = float(np.asarray(im)[0, 0, 0]) / 255.0
                        out[k, 0] = x
                        out[k, 1] = max(0.05, 1.0 - x)
                    return out

            # Index first 18 clips (including c17), leaving c18, c19 unindexed to test Phase-2 ~seq fallback!
            stats = clip_sq8.index_project(
                root, cache, "pin-sq8", "projA", FakeEncoder(),
                read_fn=lambda f: frames_store[f["source_sha256"]], max_clips=18,
            )
            self.assertEqual(stats["encoded_clips"], 18)
            self.assertGreater(stats["encoded_texts"], 10)

            plan = language.plan_scene("有人打伞")
            cdb = sqlite3.connect((root / "clips.db").as_uri() + "?mode=ro", uri=True)
            cdb.row_factory = sqlite3.Row
            visited = []
            cursor = ""
            prev_cursor = ""
            counts = Counter()
            while True:
                page = clip_sq8.read_ranked_page(cdb, cache, "pin-sq8", "projA", plan, cursor, 5, set(), counts)
                self.assertIsNotNone(page)
                rows, cursors, has_more = page
                visited.extend(r["id"] for r in rows)
                next_cur = cursors[-1] if (rows and has_more) else ""
                if next_cur:
                    self.assertGreater(next_cur, prev_cursor)
                    prev_cursor = next_cur
                    cursor = next_cur
                else:
                    break
            cdb.close()
            # Top-1 visited clip MUST be c17 (highest similarity), and full traversal covers all 20 clips once!
            self.assertEqual(visited[0], "c17")
            self.assertEqual(len(visited), 20)
            self.assertEqual(set(visited), {f"c{i:02d}" for i in range(20)})

    def test_two_pass_micro_batch_unindexed_to_7b_vote(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "vec_cache"
            img_paths = []
            for k in range(3):
                p = root / f"f{k}.jpg"
                cv2.imwrite(str(p), np.full((120, 160, 3), 80 + 20 * k, dtype=np.uint8))
                img_paths.append(str(p))

            db = sqlite3.connect(root / "clips.db")
            db.executescript("""
                CREATE TABLE clips(id TEXT PRIMARY KEY, project TEXT, src_hash TEXT, video TEXT, active INT);
                CREATE TABLE evidence_records(id TEXT, source_hash TEXT, evidence BLOB, context BLOB, policy TEXT, confirmed TEXT);
                CREATE TABLE detail(id TEXT PRIMARY KEY, payload BLOB);
            """)
            payload = mining._pack({"frame_paths": img_paths})
            # Notice: NO evidence_records row (simulating Oversea_南美 unindexed clip!)
            db.execute("INSERT INTO clips VALUES('u1','proj_raw','sh1','vid_raw',1)")
            db.execute("INSERT INTO detail VALUES('u1',?)", (payload,))
            db.commit()
            db.close()

            class FakeHybridModel:
                identity = "hybrid-v1"
                def objects(self, images):
                    boxes = [
                        dict(label="person", score=0.82, box=[0.30 + 0.04 * j, 0.44, 0.35 + 0.04 * j, 0.64])
                        for j in range(5)
                    ]
                    return [boxes for _ in images]

                def contrast(self, images, prompts):
                    return [[0.6, 0.2][:len(prompts)] for _ in images]

            class Fake7BJudge:
                identity = "qwen2-vl-7b"
                def vote(self, views, q, swap=False, **kw):
                    return [0.1, 0.85, 0.05] if swap else [0.85, 0.1, 0.05]

            plan = language.plan_scene("很多人集中在一起")
            with patch.object(search, "reserved", return_value=(set(), set(), set())), \
                 patch.object(lidar, "local_experiment", return_value=cache), \
                 patch.dict(os.environ, SCENE_HUB_SHA256="pin-tp", SCENE_HUB_REGISTRY="dummy"):
                st = two_pass.stage_window(root, cache, "pin-tp", "proj_raw", plan, "", window=8, model=FakeHybridModel())
                self.assertEqual(st["staged"], 1)
                res = search.search_page(
                    root,
                    dict(project="proj_raw", query="很多人集中在一起", mode="vote", size=2, queued_mining=True),
                    judge=Fake7BJudge(),
                )
                self.assertEqual(len(res["items"]), 1)
                self.assertEqual(res["items"][0]["uid"], "u1")
                self.assertEqual(res["items"][0]["vote"], "support")
                self.assertIn("raw_ref", res["items"][0])
                self.assertEqual(res["coverage"]["two_pass_reused"], 1)

    def test_distant_small_crowd_closeup_and_3d_frustum_proposal(self):
        # 1. Distant small crowd (box height 0.045 < 0.095) gets 5th-frame closeup while keeping 4 full views
        sizes = []
        class Judge:
            identity = "fixture"
            def vote(self, views, q, swap=False, **kw):
                sizes.append([im.size for im in views])
                return [0.1, 0.8, 0.1] if swap else [0.8, 0.1, 0.1]

        imgs = [dict(source_sha256=str(i)) for i in range(5)]
        c = dict(revision="r", source_hash="src", frames=imgs)
        tiny_marks = {2: [dict(box=[0.45 + 0.02 * k, 0.49, 0.46 + 0.02 * k, 0.535], track=k) for k in range(5)]}
        e = dict(uid="c", evidence_revision="r", source_hash="src", trigger=[0, 4], start=0, end=4,
                 keyframe=2, semantic=True, code="custom", marks=tiny_marks)
        with patch("clip_evidence.read_matching_frame", return_value=np.zeros((720, 1280, 3), np.uint8)):
            rv = review.review_event({"c": c}, e, Judge(), "很多人集中在一起")
            self.assertTrue(rv["zoomed"])
            self.assertEqual(len(sizes[0]), 5)

        # 2. Raw LiDAR 3D frustum proposal recovers near-range upright pedestrian when 2D detector missed it
        with tempfile.TemporaryDirectory() as tmp:
            sroot = Path(tmp)
            cdir = sroot / "lidar_hs_pandar128_topmiddle"
            xdir = sroot / "label_lidar_hs_pandar128_topmiddle"
            cdir.mkdir()
            xdir.mkdir()
            rng = np.random.RandomState(7)
            frame_paths = []
            timestamps = [1000.0, 1000.5, 1001.0]
            # Camera looking forward along +X LiDAR axis: cam_x = -lidar_y, cam_y = -lidar_z, cam_z = lidar_x
            R = np.array([[0.0, -1.0, 0.0], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0]], dtype=np.float64)
            rvec = cv2.Rodrigues(R)[0].ravel()
            for idx, ts in enumerate(timestamps):
                fp = sroot / f"{ts:.3f}.jpg"
                fp.write_bytes(b"jpg")
                frame_paths.append(str(fp))
                # Ground plane at z = -1.65 + thin pole (width 0.03m, height 3.2m -> reject) + upright pedestrian at x=13.5m, y=-1.0m
                g_pts = np.column_stack((rng.uniform(4.0, 22.0, 120), rng.uniform(-4.0, 4.0, 120), rng.normal(-1.65, 0.02, 120)))
                pole = np.column_stack((np.full(25, 11.0), np.full(25, 2.5), np.linspace(-1.60, 1.60, 25)))
                ped = np.column_stack((
                    rng.normal(13.5, 0.12, 32),
                    rng.normal(-1.0 + 0.15 * idx, 0.14, 32),
                    np.linspace(-1.55, 0.12, 32),
                ))
                pts = np.vstack((g_pts, pole, ped)).astype(np.float32)
                pts4 = np.hstack((pts, np.ones((len(pts), 1), dtype=np.float32)))
                bin_p = cdir / f"{ts:.3f}.bin"
                bin_p.write_bytes(struct.pack("<I", len(pts4)) + pts4.tobytes())
                xp = xdir / f"{ts:.3f}.xml"
                xp.write_text(
                    "<Root><CaptureInfo><Lidar2CamParam><cam_st_x2f_front validFlag='1'>"
                    "<intrinsic_matrix0>960</intrinsic_matrix0><intrinsic_matrix1>0</intrinsic_matrix1><intrinsic_matrix2>960</intrinsic_matrix2>"
                    "<intrinsic_matrix3>0</intrinsic_matrix3><intrinsic_matrix4>960</intrinsic_matrix4><intrinsic_matrix5>540</intrinsic_matrix5>"
                    "<intrinsic_matrix6>0</intrinsic_matrix6><intrinsic_matrix7>0</intrinsic_matrix7><intrinsic_matrix8>1</intrinsic_matrix8>"
                    f"<rotation_vector0>{float(rvec[0])}</rotation_vector0><rotation_vector1>{float(rvec[1])}</rotation_vector1><rotation_vector2>{float(rvec[2])}</rotation_vector2>"
                    "<translation_vector0>0</translation_vector0><translation_vector1>0</translation_vector1><translation_vector2>0</translation_vector2>"
                    "<distortion_coeffs0>0</distortion_coeffs0><distortion_coeffs1>0</distortion_coeffs1><distortion_coeffs2>0</distortion_coeffs2><distortion_coeffs3>0</distortion_coeffs3>"
                    "<distortion_coeffs4>0</distortion_coeffs4><distortion_coeffs5>0</distortion_coeffs5><distortion_coeffs6>0</distortion_coeffs6><distortion_coeffs7>0</distortion_coeffs7>"
                    "</cam_st_x2f_front></Lidar2CamParam></CaptureInfo></Root>",
                    encoding="utf-8",
                )

            clip = dict(
                uid="lid3d",
                group="g",
                source_hash="sh",
                revision="rev",
                frames=[dict(index=i, path=frame_paths[i], readable=True, source_sha256=f"s{i}") for i in range(3)],
                tracks=[],  # ZERO 2D detections!
                tags={},
                presets=[],
                context={},
                sensor_source=dict(sensor_root=str(sroot), frame_paths=frame_paths, frame_timestamps=timestamps),
            )
            evs = language.language_events(clip, language.plan_scene("行人20米以内"))
            self.assertEqual(len(evs), 1)
            self.assertEqual(len(clip["tracks"]), 1)
            self.assertTrue(clip["tracks"][0][0].get("lidar_proposal"))
            self.assertAlmostEqual(clip["tracks"][0][0]["range_m"], 13.5, delta=0.8)

    def test_dynamic_interaction_operators_cutin_dartout_braking(self):
        frames = [dict(index=i, readable=True, source_sha256=f"f{i}") for i in range(4)]
        mk = lambda u, tr: dict(uid=u, group="g", source_hash="s", revision="r", frames=frames, tracks=tr, tags={}, presets=[], context={})

        # 1. Cut-in (车辆变道加塞): image movement without a clock and physical references is insufficient
        straight_car = [[dict(frame=i, label="car", score=0.9, box=[0.18, 0.45, 0.30, 0.62]) for i in range(4)]]
        cutin_car = [[dict(frame=i, label="car", score=0.9, box=[0.18 + 0.08 * i, 0.45, 0.31 + 0.085 * i, 0.63 + 0.01 * i]) for i in range(4)]]
        p_cutin = language.plan_scene("前方车辆变道加塞")
        self.assertEqual(language.language_events(mk("a", straight_car), p_cutin), [])
        self.assertEqual(language.language_events(mk("b", cutin_car), p_cutin), [])

        # 2. Dart-out (行人从车后冲出): insufficient frames or unknown timing cannot establish velocity
        ped_cross = [dict(frame=i, label="person", score=0.85, box=[0.34 + 0.04 * i, 0.44, 0.38 + 0.04 * i, 0.62]) for i in range(4)]
        occ_car = [dict(frame=i, label="car", score=0.92, box=[0.16, 0.40, 0.33, 0.64]) for i in range(4)]
        p_dart = language.plan_scene("行人从车后冲出")
        self.assertEqual(language.language_events(mk("c", [ped_cross]), p_dart), [])
        # Already visible in the very first frame is not proof of emergence.
        self.assertEqual(language.language_events(mk("d", [occ_car, ped_cross]), p_dart), [])
        late = [dict(d,frame=d["frame"]+2) for d in ped_cross]
        frames.extend(dict(index=i,readable=True,source_sha256=f"f{i}") for i in (4,5))
        occluder = occ_car + [dict(occ_car[-1],frame=i) for i in (4,5)]
        self.assertEqual(language.language_events(mk("d2",[occluder,late]),p_dart),[])

        # 3. Hard braking (前车急刹亮刹车灯): require closing motion AND onset of visible brake lights
        receding = [[dict(frame=i, label="car", score=0.9, box=[0.44 + 0.005 * i, 0.46, 0.56 - 0.005 * i, 0.58 - 0.01 * i]) for i in range(4)]]
        looming = [[dict(frame=i, label="car", score=0.9, box=[0.42 - 0.02 * i, 0.44 - 0.01 * i, 0.58 + 0.02 * i, 0.60 + 0.03 * i]) for i in range(4)]]
        p_brake = language.plan_scene("前车急刹亮刹车灯")
        with patch.object(ego_flow, "brake_lamp_score", return_value=0.0):
            self.assertEqual(language.language_events(mk("e", receding), p_brake), [])
            self.assertEqual(language.language_events(mk("f", looming), p_brake), [])
        with patch.object(ego_flow,"brake_lamp_score",return_value=.05):
            self.assertEqual(language.language_events(mk("steady",looming),p_brake),[])
        with patch.object(ego_flow,"brake_lamp_score",side_effect=lambda c,i,b: .04 if i>=1 else .0):
            self.assertEqual(language.language_events(mk("lit",looming),p_brake),[])
            self.assertEqual(language.language_events(mk("light_only",straight_car),p_brake),[])

    def test_bilateral_lamps(self):
        clip={"frames":[dict(readable=True,source_sha256="fixture")]}
        im=np.zeros((100,100,3),np.uint8)
        with patch.object(ego_flow.ce,"read_matching_frame",return_value=im):
            im[:]=(0,225,230)
            self.assertEqual(ego_flow.brake_lamp_score(clip,0,[0,0,1,1]),0)
            im[45:54,8:22]=(0,0,225)
            self.assertEqual(ego_flow.brake_lamp_score(clip,0,[0,0,1,1]),0)
            im[45:54,78:92]=(0,0,225)
            self.assertGreater(ego_flow.brake_lamp_score(clip,0,[0,0,1,1]),.012)

    def test_following_or_side_lane_not_cutin(self):
        for xs in ([.41,.45,.47,.49],[.12,.18,.22,.27],[.1,.2,.48,.49]):
            pts=[dict(frame=i,box=[x-.06,.42,x+.06,.6]) for i,x in enumerate(xs)]
            self.assertIsNone(language.scene_motion.cut_proposal(pts,[0,.1,.2,.3]))

    def test_same_source_diversity_cap_and_negative_feedback_suppression(self):
        # 1. Same-video slice normalization & continuous camera folder 45s epoch bucketing
        self.assertEqual(diversity.source_group_key("/mnt/sea/202611_bag08-0"), "/mnt/sea/202611_bag08")
        self.assertEqual(diversity.source_group_key("/mnt/sea/202611_bag08-30"), "/mnt/sea/202611_bag08")
        g1 = diversity.source_group_key("seq:/mnt/cam/136210_vin", {"frame_paths": ["/mnt/cam/1783939890.100.jpg"]})
        g2 = diversity.source_group_key("seq:/mnt/cam/136210_vin", {"frame_paths": ["/mnt/cam/1783939898.500.jpg"]})
        g3 = diversity.source_group_key("seq:/mnt/cam/136210_vin", {"frame_paths": ["/mnt/cam/1783940500.100.jpg"]})
        self.assertEqual(g1, g2)
        self.assertNotEqual(g1, g3)
        self.assertEqual(diversity.max_per_source(20, {}), 2)
        self.assertEqual(diversity.max_per_source(5, {}), 0)

        # 2. Online negative-feedback vector suppression
        v_awning = np.array([0.98, 0.20, 0.0, 0.0], dtype=np.float32)
        v_awning /= np.linalg.norm(v_awning)
        v_real_umb = np.array([0.25, 0.96, 0.10, 0.0], dtype=np.float32)
        v_real_umb /= np.linalg.norm(v_real_umb)
        sup = diversity.FeedbackSuppressor([v_awning], [v_real_umb])
        near_dup_awning = np.array([0.97, 0.22, 0.02, 0.0], dtype=np.float32)
        self.assertTrue(sup.should_suppress(near_dup_awning))
        self.assertFalse(sup.should_suppress(v_real_umb))


if __name__ == "__main__":
    unittest.main()
