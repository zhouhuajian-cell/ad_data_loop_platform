from copy import deepcopy
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from test_scene_mining import example
import perception_engine as engine
import scene_mining as m
import scene_search as search
import model_feedback
import incremental_training
import clip_flow


class Plans(unittest.TestCase):
    def test_legacy_scenes(self):
        for name,phrase in m.scenarios.TITLES.items():
            plan=engine.plan_scene(phrase)
            self.assertEqual(plan["branches"][0]["preset"],name)
        self.assertEqual(engine.plan_scene("帮我找前方大货车的场景")["branches"][0]["preset"],"back_truck")
        self.assertEqual(engine.plan_scene("白色货车")["recommended"],"ground")
        self.assertEqual(engine.plan_scene("洒水车")["recommended"],"ground")
        self.assertEqual(len(engine.plan_scene("水马或者路桩")["branches"]),2)

    def test_join_direction_and_missing_track(self):
        c=example()
        c["tags"]=dict(time=["夜晚"],weather=["雨天"])
        other=deepcopy(c["tracks"][0])
        for d in other:
            d.update(label="motorcycle",raw_label="motorcycle",x_m=d["x_m"]+6)
        c["tracks"].append(other)
        plan=engine.plan_scene("帮我挖掘夜间雨天，前方有摩托车，摩托车后面跟着一辆大货车的场景")
        event,=engine.language_events(c,plan)
        self.assertEqual(event["routes"],["metric"])
        self.assertFalse(engine.language_events(c,engine.plan_scene("摩托车跟着大货车")))
        self.assertTrue(engine.language_events(c,engine.plan_scene("货车跟随摩托车持续2秒")))
        for d in other:
            d.pop("x_m")
            d["box"]=[.4,.2,.55,.5]
        self.assertEqual(engine.language_events(c,plan)[0]["routes"],["image_proxy"])
        other[2]["frame"]=9
        self.assertFalse(engine.language_events(c,engine.plan_scene("货车跟随摩托车连续5帧")))
        c["tags"].pop("time")
        flags=set()
        self.assertFalse(engine.language_events(c,plan,flags))
        self.assertIn("missing_time",flags)

    def test_filters(self):
        c=example()
        self.assertTrue(engine.language_events(c,engine.plan_scene("雪天持续2秒货车")))
        self.assertTrue(engine.language_events(c,engine.plan_scene("货车TTC小于3秒")))
        self.assertFalse(engine.language_events(c,engine.plan_scene("至少两辆货车")))
        self.assertFalse(engine.language_events(c,engine.plan_scene("货车排除行人连续7帧")))
        self.assertFalse(engine.language_events(c,engine.plan_scene("货车20米以内")))
        self.assertTrue(engine.language_events(c,engine.plan_scene("雪天")))
        self.assertEqual(engine.plan_scene("雪天大货车"),engine.plan_scene(" 雪天大货车 "))
        for invalid in ["白天夜间行人","货车排除货车","前方货车超过10秒","行人10米到5米",
                        "行人-3米内","雪天或","夜间摩托车或自行车","不要雪天"," "]:
            with self.subTest(query=invalid),self.assertRaises(ValueError):
                engine.plan_scene(invalid)

    def test_generalized_natural_language_scenes(self):
        crowd=engine.plan_scene("很多人集中在一起")
        b0=crowd["branches"][0]
        self.assertEqual(b0["open"],"")
        self.assertEqual(b0["targets"],["person"])
        self.assertEqual(b0["rule"]["count"],4)
        self.assertTrue(b0["rule"]["cluster"])
        self.assertTrue(b0["semantic"])
        self.assertEqual(crowd["recommended"],"vote")

        # 0-person or scattered pedestrians must NOT pass Stage-1 crowd geometry.
        empty_clip=example()
        for t in empty_clip["tracks"]:
            for d in t:
                d.update(label="car",raw_label="car")
        self.assertEqual(engine.language_events(empty_clip,crowd),[])

        scattered=example()
        scattered["tracks"]=[]
        for tid,x in enumerate((.06,.34,.68,.94)):
            scattered["tracks"].append([
                dict(frame=f,label="person",raw_label="person",score=.85,box=[x-.02,.48,x+.02,.64])
                for f in range(2,6)
            ])
        self.assertEqual(engine.language_events(scattered,crowd),[])

        # Clustered crowd (>=4 people close in x, ground y, and scale, even with partial track swap) matches.
        clustered=example()
        clustered["tracks"]=[]
        offsets=[(.48,.50,.66),(.52,.51,.67),(.56,.49,.66),(.60,.50,.67),(.54,.50,.66)]
        for tid,(cx,top,bot) in enumerate(offsets):
            frames=range(2,5) if tid==3 else range(3,6) if tid==4 else range(2,6)
            clustered["tracks"].append([
                dict(frame=f,label="person",raw_label="person",score=.86,box=[cx-.02,top,cx+.02,bot])
                for f in frames
            ])
        hit,=engine.language_events(clustered,crowd)
        self.assertEqual(hit["routes"],["cluster_tracks"])
        self.assertTrue(hit["semantic"])
        self.assertIn("很多人集中在一起",hit["review_question"])
        ranked=search.quality.choose(clustered,[hit],crowd)
        self.assertNotEqual(ranked["focus"]["grade"],"uncertain")

        # Diverse generalized natural-language queries compile to structured anchors + 7B semantic review.
        motos=engine.plan_scene("路边停着很多摩托车")
        self.assertEqual(motos["branches"][0]["targets"],["motorcycle"])
        self.assertEqual(motos["branches"][0]["rule"]["zone"],"side")
        self.assertEqual(motos["branches"][0]["rule"]["count"],4)
        self.assertEqual(motos["recommended"],"vote")

        wrong_way=engine.plan_scene("货车逆行")
        self.assertEqual(wrong_way["branches"][0]["targets"],["truck"])
        self.assertTrue(wrong_way["branches"][0]["semantic"])
        self.assertEqual(wrong_way["recommended"],"vote")

        umbrella=engine.plan_scene("下雨天有人打伞过马路")
        self.assertEqual(umbrella["branches"][0]["tags"],{"weather":"雨天"})
        self.assertEqual(umbrella["branches"][0]["targets"],["person"])
        self.assertTrue(umbrella["branches"][0]["rule"]["crossing"])
        self.assertEqual(umbrella["recommended"],"vote")

        cross_plan=engine.plan_scene("有人过马路")
        stationary=example()
        stationary["tracks"]=[[dict(frame=f,label="person",raw_label="person",score=.9,box=[.28,.45,.34,.70]) for f in range(2,6)]]
        self.assertEqual(engine.language_events(stationary,cross_plan),[])
        moving=example()
        moving["tracks"]=[[dict(frame=f,label="person",raw_label="person",score=.9,box=[.28+.03*(f-2),.45,.34+.03*(f-2),.70]) for f in range(2,6)]]
        self.assertEqual(len(engine.language_events(moving,cross_plan)),1)

        junction_crowd=engine.plan_scene("十字路口多个人聚集")
        c_no_junc=deepcopy(clustered)
        c_no_junc["tags"]={"junction":["无路口"]}
        self.assertEqual(engine.language_events(c_no_junc,junction_crowd),[])
        c_unlabeled_junc=deepcopy(clustered)
        c_unlabeled_junc["tags"]={"junction":[]}
        self.assertEqual(len(engine.language_events(c_unlabeled_junc,junction_crowd)),1)

        water=engine.plan_scene("路面积水反光")
        self.assertEqual(water["branches"][0]["targets"],[])
        self.assertTrue(water["branches"][0]["semantic"])
        self.assertEqual(water["recommended"],"vote")


class Api(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name)
        self.db=self.root/"clips.db"
        frames=example()["frames"]
        for f in frames:
            f.update(objects=[],speed_bumps={},height=32,width=32)
        self.frames=frames
        with closing(sqlite3.connect(self.db)) as c,c:
            c.executescript("""
                CREATE TABLE clips(id TEXT,project TEXT,src_hash TEXT,video TEXT,active INTEGER);
                CREATE TABLE evidence_records(id TEXT,source_hash TEXT,evidence BLOB,context BLOB,policy TEXT,confirmed TEXT);
                CREATE TABLE detail(id TEXT,payload BLOB);""")
            for uid in ("a","b","c"):
                c.execute("INSERT INTO clips VALUES (?,?,?,?,1)",(uid,"p",uid,uid))
                c.execute("INSERT INTO evidence_records VALUES (?,?,?,?,?,?)",
                          (uid,uid,m._pack(dict(detection=dict(frames=frames))),None,"version",
                           json.dumps(dict(weather=["雪天"],static_obstacles=["路桩"]))))
                c.execute("INSERT INTO detail VALUES (?,?)",(uid,m._pack(dict(frame_paths=[f["path"] for f in frames]))))
        self.body=dict(project="p",query="路桩",size=1)

    def test_feedback_and_isolation(self):
        before=self.db.read_bytes()
        with patch.object(clip_flow,"ROOT",self.root):
            result=clip_flow.act(dict(self.body,action="mine_scene"))
        self.assertEqual(result["next"],"a")
        label=result["label"]
        self.assertFalse(result["items"][0]["training_eligible"])
        self.assertEqual(model_feedback.latest(self.root),[])
        cursor=dict(self.body,cursor="a",plan_id=result["plan_id"])
        self.assertEqual(engine.search_page(self.root,cursor)["next"],"b")
        with self.assertRaises(ValueError):
            engine.search_page(self.root,dict(cursor,query="雪天"))
        with patch.object(search,"reserved",return_value=({"a"},set(),set())):
            self.assertEqual(engine.search_page(self.root,self.body)["coverage"]["reserved"],1)
        body=dict(label=label,decision="yes",scene_query="路桩",revision=0,start=0,end=4)
        args=(self.root,"a",dict(src_hash="a",video="a"),result["items"][0]["evidence_revision"],self.frames)
        with self.assertRaises(ValueError):
            model_feedback.event(*args,dict(body,scene_query="货车"))
        rev=model_feedback.event(*args,body)
        profile=dict(family="temporal",label=label)
        self.assertEqual(len(incremental_training.collect(profile,self.root,set())),1)
        self.assertEqual(incremental_training.collect(profile,self.root,{"1"}),[])
        model_feedback.event(*args,dict(body,decision="withdraw",revision=rev))
        self.assertEqual(incremental_training.collect(profile,self.root,set()),[])
        self.assertEqual(before,self.db.read_bytes())

    def test_shared_fusion_only_writes_shadow(self):
        import perception_fusion as policy
        env={"PERCEPTION_FUSION_MODE":"shadow","SCENE_HUB_SHA256":"c"*64}
        frame=np.zeros((32,32,3),np.uint8)
        adapter=Mock(identity="production@test",fusion_hub=env["SCENE_HUB_SHA256"],fusion_fast_pin="")
        adapter.fusion_fast.return_value=[dict(label="truck",box=[5,5,26,25],score=.91)]
        with patch.dict("os.environ",env),patch.object(search.ce,"read_matching_frame",return_value=frame):
            req=dict(self.body,query="货车",mode="evidence",queued_mining=True,fusion_pin=policy.contract())
            before=self.db.read_bytes()
            page=engine.search_page(self.root,req,ground=adapter)
            self.assertFalse(page["items"])
            self.assertEqual(len(page["fusion_shadow"]),1)
            event=page["fusion_shadow"][0]
            self.assertFalse(event["training_eligible"])
            self.assertFalse(event["baseline_hit"])
            self.assertTrue(event["observations"])
            self.assertEqual(before,self.db.read_bytes())
            with self.assertRaises(ValueError):
                engine.search_page(self.root,dict(req,fusion_pin={"version":"wrong"}),ground=adapter)

    def test_traffic_sign_routes(self):
        svc=Mock(identity="production@fixture")
        svc.signs.return_value=[dict(label="traffic sign",tsr_class="guide",source="tsr_sign.pt",
                                     score=.92,box=[4,6,23,26])]
        request=dict(self.body,query="道路交通标识牌",mode="auto")
        with patch.object(search.ce,"read_matching_frame",return_value=np.zeros((32,32,3),np.uint8)):
            result=engine.search_page(self.root,request,ground=svc)
        self.assertTrue(result["items"])
        self.assertGreater(result["coverage"]["tsr_frames"],0)
        self.assertFalse(result["items"][0]["training_eligible"])
        svc.assert_not_called()
        with patch.dict("os.environ",SCENE_HUB_REGISTRY=""),self.assertRaises(RuntimeError):
            engine.search_page(self.root,request)
        for f in self.frames:
            f["signs"]=[dict(label="guide",score=.9,box=[.2,.2,.45,.5])]
        with closing(sqlite3.connect(self.db)) as c,c:
            c.execute("UPDATE evidence_records SET evidence=?",(m._pack(dict(detection=dict(frames=self.frames))),))
        self.assertTrue(engine.search_page(self.root,dict(request,mode="evidence"))["items"])
        for f in self.frames:
            f["signs"][0]["label"]="signal"
        with closing(sqlite3.connect(self.db)) as c,c:
            c.execute("UPDATE evidence_records SET evidence=?",(m._pack(dict(detection=dict(frames=self.frames))),))
        self.assertFalse(engine.search_page(self.root,dict(request,mode="evidence"))["items"])

    def test_open_and_review(self):
        im=np.zeros((32,32,3),np.uint8)
        def ground(im,labels):
            return [dict(label="forklift",box=[1,2,15,18],score=.7)]
        with patch.object(search.ce,"read_matching_frame",return_value=im):
            r=engine.search_page(self.root,dict(self.body,query="叉车",mode="auto"),ground=ground)
            self.assertEqual(len(r["items"]),1)
            self.assertEqual(r["items"][0]["end"]-r["items"][0]["start"],2)
            self.assertEqual(r["coverage"]["grounded_frames"],2)
            judge=Mock(identity="mock")
            judge.vote.side_effect=[[.8,.2,0],[.2,.8,0]]
            r=engine.search_page(self.root,dict(self.body,mode="vote"),judge=judge)
            self.assertEqual(r["items"][0]["vote"],"support")
            self.assertFalse(r["items"][0]["training_eligible"])
            self.assertEqual(judge.vote.call_count,2)
            judge.vote.side_effect=[[.1,.9,0],[.9,.1,0]]
            r=engine.search_page(self.root,dict(self.body,query="叉车",mode="vote"),judge=judge)
            self.assertFalse(r["items"])
            self.assertEqual(r["coverage"]["vote_reject"],1)
        self.assertFalse(engine.search_page(self.root,dict(self.body,query="叉车"))["items"])
        self.assertFalse(model_feedback.latest(self.root))
        with self.assertRaises(ValueError):
            engine.search_page(self.root,dict(self.body,source="other"))
        with patch.dict("os.environ",SCENE_HUB_REGISTRY=""),self.assertRaises(RuntimeError):
            engine.search_page(self.root,dict(self.body,mode="vote"))

    def test_semantic_vlm_gate_blocks_false_positives_and_accepts_support(self):
        # Populate clip 'a' with a 4-person cluster and clip 'b' with 0 persons.
        crowd_frames=deepcopy(self.frames)
        for f in crowd_frames:
            f["objects"]=[
                dict(label="person",score=.88,box=[.45+.04*k,.48,.49+.04*k,.66])
                for k in range(4)
            ]
        with closing(sqlite3.connect(self.db)) as c,c:
            c.execute("UPDATE evidence_records SET evidence=? WHERE id='a'",
                      (m._pack(dict(detection=dict(frames=crowd_frames))),))
        im=np.zeros((32,32,3),np.uint8)
        judge=Mock(identity="qwen2-vl-7b")
        with patch.object(search.ce,"read_matching_frame",return_value=im):
            # Rejected by 7B VLM -> excluded from items so quota is never polluted.
            judge.vote.side_effect=[[.05,.95,0.],[.95,.05,0.]]
            rej=engine.search_page(self.root,dict(project="p",query="很多人集中在一起",mode="vote",size=2),judge=judge)
            self.assertEqual(rej["items"],[])
            self.assertEqual(rej["coverage"]["vote_reject"],1)
            # AB/BA order disagreement -> unclear -> also excluded from items.
            judge.vote.side_effect=[[.85,.15,0.],[.80,.20,0.]]
            unc=engine.search_page(self.root,dict(project="p",query="很多人集中在一起",mode="vote",size=2),judge=judge)
            self.assertEqual(unc["items"],[])
            self.assertEqual(unc["coverage"]["vote_unclear"],1)
            # Supported consistently across AB and BA -> accepted and eligible for quota!
            judge.vote.side_effect=[[.92,.08,0.],[.06,.94,0.]]
            acc=engine.search_page(self.root,dict(project="p",query="很多人集中在一起",mode="vote",size=2),judge=judge)
            self.assertEqual(len(acc["items"]),1)
            self.assertEqual(acc["items"][0]["uid"],"a")
            self.assertEqual(acc["items"][0]["vote"],"support")
            self.assertTrue(acc["items"][0]["order_agreement"])
            self.assertNotEqual(acc["items"][0]["focus"]["grade"],"uncertain")
            # Zero-target open semantic query never dumps unverified hits in evidence mode.
            ev_only=engine.search_page(self.root,dict(project="p",query="路面积水反光",mode="evidence",size=2))
            self.assertEqual(ev_only["items"],[])
            self.assertEqual(ev_only["coverage"]["skipped_unverified_semantic"],2)

    def test_lidar_physical_fusion_without_gt_leakage(self):
        import struct
        sensor_root=self.root/"sensor_clip"
        (sensor_root/"cam_st_x2f_front").mkdir(parents=True)
        (sensor_root/"lidar_hs_pandar128_topmiddle").mkdir()
        (sensor_root/"label_lidar_hs_pandar128_topmiddle").mkdir()
        stems=["100.000","100.500","101.000","101.500"]
        # Pinhole camera looking along +X_lidar: X_cam = -Y_lidar, Y_cam = -Z_lidar, Z_cam = X_lidar
        import cv2
        R=np.array([[0.,-1.,0.],[0.,0.,-1.],[1.,0.,0.]],dtype=np.float64)
        rvec,_=cv2.Rodrigues(R)
        paths=[]
        for idx,st in enumerate(stems):
            jp=sensor_root/"cam_st_x2f_front"/(st+".jpg")
            jp.write_bytes(b"stub")
            paths.append(str(jp))
            # Raw point cloud: road ground at z=-1.6 + pedestrian cluster around (x=12m, y=0m, z=0m)
            pts=[]
            for gx in np.linspace(5,25,15):
                for gy in (-2.,-1.,0.,1.,2.):
                    pts.append((gx,gy,-1.6,10.))
            for dz in (-.4,-.1,.2,.5,.7):
                for dy in (-.2,0.,.2):
                    pts.append((12.0,dy,dz,25.))
            buf=bytearray(struct.pack("<I",len(pts)))
            for p in pts:
                buf.extend(struct.pack("<ffff",*p))
            (sensor_root/"lidar_hs_pandar128_topmiddle"/(st+".bin")).write_bytes(bytes(buf))
            # XML contains ONLY calibration & EgoPoseParam, with EMPTY <LabelInfo/> (zero GT leakage!)
            xml=f"""<?xml version="1.0" encoding="utf-8"?><Lidar><CaptureInfo>
            <Lidar2CamParam><cam_st_x2f_front validFlag="1">
              <intrinsic_matrix0>960.0</intrinsic_matrix0><intrinsic_matrix1>0</intrinsic_matrix1><intrinsic_matrix2>960.0</intrinsic_matrix2>
              <intrinsic_matrix3>0</intrinsic_matrix3><intrinsic_matrix4>960.0</intrinsic_matrix4><intrinsic_matrix5>540.0</intrinsic_matrix5>
              <intrinsic_matrix6>0</intrinsic_matrix6><intrinsic_matrix7>0</intrinsic_matrix7><intrinsic_matrix8>1</intrinsic_matrix8>
              <rotation_vector0>{rvec[0,0]}</rotation_vector0><rotation_vector1>{rvec[1,0]}</rotation_vector1><rotation_vector2>{rvec[2,0]}</rotation_vector2>
              <translation_vector0>0</translation_vector0><translation_vector1>0</translation_vector1><translation_vector2>0</translation_vector2>
            </cam_st_x2f_front></Lidar2CamParam>
            <EgoPoseParam validFlag="1"><wx>{idx*1.0}</wx><wy>0.0</wy><wz>0.0</wz><yaw>0.0</yaw></EgoPoseParam>
            </CaptureInfo><LabelInfo/></Lidar>"""
            (sensor_root/"label_lidar_hs_pandar128_topmiddle"/(st+".xml")).write_text(xml,encoding="utf-8")

        clip=example()
        clip["frames"]=[dict(index=i,path=paths[i],readable=True,source_sha256="s"+str(i),width=1920,height=1080) for i in range(4)]
        clip["times"]=[100.0+.5*i for i in range(4)]
        clip["sensor_source"]=dict(sensor_root=str(sensor_root),native_sensor=True,frame_paths=paths,frame_timestamps=clip["times"])
        clip["tracks"]=[[dict(frame=i,label="person",raw_label="person",score=.9,box=[.46,.38,.54,.62]) for i in range(4)]]

        # 1. Raw .bin LiDAR point cloud unlocks metric query "行人20米以内" without stored ranges!
        p20=engine.plan_scene("行人20米以内")
        hits=engine.language_events(deepcopy(clip),p20)
        self.assertEqual(len(hits),1)
        with patch.dict("os.environ",SCENE_DISABLE_LIDAR="1"):
            self.assertEqual(engine.language_events(deepcopy(clip),p20),[])

        # 2. Ego-turn fake crossing (world_xy constant -> v_world = 0) rejected by 3D LiDAR, true crossing accepted.
        cross_plan=engine.plan_scene("有人过马路")
        fake_cross=deepcopy(clip)
        fake_cross["context"]={"lidar_events":{"ego_speed_mps":[3.0]*4}}
        fake_cross["tracks"]=[[
            dict(frame=i,label="person",raw_label="person",score=.9,box=[.30+.05*i,.42,.36+.05*i,.68],
                 x_m=12.0,y_m=2.0,range_m=12.16,world_xy=(15.0,2.0),ego_yaw=.1*i,obs_ts=100.0+.5*i)
            for i in range(4)
        ]]
        fake_cross["sensor_source"]=None
        self.assertEqual(engine.language_events(fake_cross,cross_plan),[])
        true_cross=deepcopy(fake_cross)
        for i,d in enumerate(true_cross["tracks"][0]):
            d["world_xy"]=(15.0,-1.5+1.0*i)
        ev_cross,=engine.language_events(true_cross,cross_plan)
        self.assertIn("lidar_3d",ev_cross["routes"])

        # 3. Fast highway (ego_speed = 14 m/s) fake congestion rejected by LiDAR odometry.
        jam_plan=engine.plan_scene("道路拥堵很多车排队")
        fast_jam=deepcopy(clip)
        fast_jam["sensor_source"]=None
        fast_jam["context"]={"lidar_events":{"ego_speed_mps":[14.0]*4}}
        fast_jam["tracks"]=[
            [dict(frame=i,label="car",raw_label="car",score=.9,box=[.25+.12*k,.45,.33+.12*k,.62]) for i in range(4)]
            for k in range(4)
        ]
        self.assertEqual(engine.language_events(fast_jam,jam_plan),[])
        slow_jam=deepcopy(fast_jam)
        slow_jam["context"]={"lidar_events":{"ego_speed_mps":[1.4]*4}}
        self.assertEqual(len(engine.language_events(slow_jam,jam_plan)),1)

        # 4. 2D perspective-overlap fake crowd (scattered 6m..36m in 3D depth) rejected by 3D LiDAR.
        crowd_plan=engine.plan_scene("很多人集中在一起")
        fake_crowd=deepcopy(clip)
        fake_crowd["_lidar_index"]=False
        fake_crowd["context"]={"lidar_events":{"ego_speed_mps":[2.0]*4}}
        fake_crowd["tracks"]=[
            [dict(frame=i,label="person",raw_label="person",score=.88,
                  box=[.46+.02*k,.46,.50+.02*k,.64],x_m=6.0+10.0*k,y_m=0.5*k,range_m=6.0+10.0*k)
             for i in range(4)]
            for k in range(4)
        ]
        with patch("scene_lidar.measure_frames",return_value=True):
            self.assertEqual(engine.language_events(fake_crowd,crowd_plan),[])
            real_crowd=deepcopy(fake_crowd)
            for k,tr in enumerate(real_crowd["tracks"]):
                for d in tr:
                    d.update(x_m=12.0+.8*k,y_m=-.6+.5*k,range_m=12.2+.8*k)
            ev_crowd,=engine.language_events(real_crowd,crowd_plan)
            self.assertIn("lidar_3d",ev_crowd["routes"])

    def test_opt_in_discovery(self):
        plan=dict(profiles=[],clips=self.root,scene_language=dict(threshold=.5,lr=.001,min_each=10,epochs=1))
        self.assertFalse(incremental_training.scene_profiles(plan))
        for query in ("摩托车后面跟着货车","叉车"):
            spec=engine.plan_scene(query)
            body=dict(scene_query=query,label=search.label_for(spec),start=0,end=4,decision="no",revision=0)
            model_feedback.event(self.root,"a",dict(src_hash="a",video="a"),"rev",self.frames,body)
        profiles=incremental_training.scene_profiles(plan)
        self.assertEqual(len(profiles),1)
        self.assertEqual(profiles[0]["label"],search.label_for(engine.plan_scene("摩托车后面跟着货车")))
        self.assertFalse(incremental_training.scene_profiles(dict(plan,scene_language=None)))

    def test_busy_auto_visible_and_explicit_vote_fails(self):
        import scene_adapter
        with patch.dict("os.environ",SCENE_HUB_REGISTRY="bound"),patch.object(
                scene_adapter,"bound_models",side_effect=scene_adapter.GpuBusy("busy")):
            page=engine.search_page(self.root,dict(self.body,query="前方货车",mode="auto"))
            self.assertEqual(page["plan"]["recommended"],"vote")
            self.assertEqual(page["mode"],"evidence")
            self.assertIn("busy",page["warnings"][-1])
            with self.assertRaises(scene_adapter.GpuBusy):
                engine.search_page(self.root,dict(self.body,mode="vote"))
