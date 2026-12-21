"""Combine independent context models, pixel geometry and aligned sensor evidence."""
from collections import Counter

POLICY = "clip-context-sensor-fusion-v10"


def fuse(summary, context, verified, manual):
    import clip_evidence as E
    lidar=context.get("lidar_events") or {}
    metadata=lidar.get("metadata_candidates") or {}
    source_frames=lidar.get("metadata_sources") or []
    valid_sensor=bool(source_frames) and len(source_frames)==summary.get("frames") and lidar.get("source_frame_count")==summary.get("frames")
    observations=context.get("geometry",{}).get("observations",[])
    runs=context.get("runs",[])
    evidence={}

    def count(predicate):
        return sum(bool(predicate(o)) for o in observations)

    def votes(dim,labels):
        counts=[]
        for run in runs:
            rows=run.get("scores",{}).get(dim,[])
            counts.append(sum(r.get("label") in labels for r in rows)/len(rows) if rows else 0)
        return counts

    def supported(dim,labels,threshold=.5):
        return bool(votes(dim,labels)) and max(votes(dim,labels))>=threshold

    def ranked_support(dim,labels):
        scores=[]
        for run in runs:
            rows=run.get("scores",{}).get(dim,[])
            if rows:
                scores.append(sum(next((v["label"] for v in row.get("top",[]) if v["label"]!="unknown"),None) in labels for row in rows)/len(rows))
        return scores

    def add(dim,label,method,frames=None,extra=None,multi=False):
        if dim in manual:
            return
        current=set(verified.get(dim,[]))
        if current and label not in current and not multi:
            candidates=context.setdefault("candidate",{}).setdefault(dim,[])
            if label not in candidates:candidates.append(label)
            return
        current.add(label)
        if multi and dim=="events":current.discard("无事件")
        verified[dim]=sorted(current)
        proof=dict(method=method,policy=POLICY,frames=frames or [o["frame"] for o in observations],
                   model_votes={r["model"]:E.stable_vote(r,dim) for r in runs if "model" in r and dim in E.CONTEXT_DIMS})
        if valid_sensor:proof["annotation_sources"]=source_frames
        if extra:proof.update(extra)
        evidence.setdefault(dim,{})[label]=proof
        context.setdefault("verified",{})[dim]=verified[dim]
        previous=context.setdefault("proof",{}).get(dim)
        if previous:
            previous.setdefault("fusion_support",{})[label]=proof
        else:context["proof"][dim]=proof

    # Raw point clouds corroborate the existing visual identity and track. They
    # establish measured range, while class identity remains grounded in pixels.
    if lidar.get("state") == "raw_lidar_calibrated":
        ranges = lidar.get("camera_object_ranges", [])
        for label, tracks in summary.get("proof", {}).get("objects", {}).items():
            for track in tracks:
                matches = [row for row in ranges if E.OBJECTS.get(row.get("label")) == label and any(
                    i == row["frame"] and E.overlap(box,row["box"]) >= .5
                    for i,box in zip(track.get("frames",[]),track.get("boxes",[])))]
                if len({row["frame"] for row in matches}) >= 3:
                    track["raw_lidar_support"] = matches
                    evidence.setdefault("objects",{}).setdefault(label,dict(method="相机连续目标轨迹与标定点云测距一致",tracks=[]))["tracks"].append(matches)

    road_visible=count(lambda o:o.get("road_pixels",0)>=4500)
    sky_visible=count(lambda o:o.get("sky",0)>=.05)
    wet_supported=supported("road_surface",{"湿滑路面","积水"},.625)
    rain_supported=supported("weather",{"雨天"},.5)
    dry_supported=supported("road_surface",{"干燥路面"},.625)
    wet_cues=count(lambda o:o.get("wiper",False))
    # All sources use the visual path. XML is optional corroboration.
    def dual(dim, label, threshold=.625):
        scores=ranked_support(dim,{label})
        return len(scores)>=2 and min(scores)>=threshold

    old_weather=(context.get("proof",{}).get("weather") or {})
    if ("weather" not in manual and verified.get("weather")==["晴天"] and
        old_weather.get("method")=="连续有效夜间源天气标注与可见画面无降雨证据" and
        not dual("weather","晴天") and not supported("weather",{"晴天"},.5)):
        verified["weather"]=[]
        context["verified"]["weather"]=[]
        context["proof"].pop("weather",None)
        context.setdefault("retractions",[]).append(dict(dim="weather", values=["晴天"], reason="缺少夜间晴天的正向画面证据"))
    if road_visible>=3:
        if dual("scene","城市道路") and count(lambda o:o.get("building",0)>=.06 and o.get("sidewalk",0)>=.004)>=3:
            add("scene","城市道路","双视觉模型与实际建筑、人行道分割")
        if dual("scene","高速公路") and count(lambda o:o.get("building",0)<=.08 and o.get("road",0)>=.10 and (o.get("guardrail_fraction",0)>.005 or o.get("barrier_fraction",0)>.005))>=3:
            add("scene","高速公路","双视觉模型与实际道路、隔离结构分割")
        if dual("scene","乡村道路") and count(lambda o:o.get("vegetation",0)>=.20 and o.get("building",0)<=.05)>=3:
            add("scene","乡村道路","双视觉模型与实际植被、建筑分割")
        if not verified.get("scene") and max(ranked_support("scene",{"乡村道路"}),default=0)>=.75 and count(
            lambda o:o.get("vegetation",0)>=.30 and o.get("building",0)<=.025 and o.get("road",0)>=.09 and o.get("sky",0)>=.08)>=4:
            add("scene","乡村道路","连续相机乡间植被及开放路面、独立视觉模型")
        if not verified.get("scene") and max(ranked_support("scene",{"乡村道路","高速公路","匝道"}),default=0)>=.75 and count(
            lambda o:o.get("vegetation",0)>=.07 and o.get("building",0)<=.035 and o.get("road",0)>=.085 and o.get("sky",0)>=.12 and o.get("sidewalk",0)<=.006)>=4:
            add("scene","郊外道路","多帧可见郊外植被、开放天空、稀疏建筑和连续行车道路")
        if dual("weather","雨天") and wet_cues>=1 and wet_supported:
            add("weather","雨天","连续相机雨刷、湿路及双视觉模型一致")
        if dual("weather","晴天") and count(lambda o:o.get("sky",0)>=.05 and o.get("sky_blue",0)>=.15)>=3 and not rain_supported:
            add("weather","晴天","连续实际蓝天与双视觉模型一致")
        if dual("weather","阴天") and count(lambda o:o.get("sky",0)>=.08 and o.get("gray_sky",0)>=.85 and o.get("sky_blue",0)<=.05)>=4 and not rain_supported:
            add("weather","阴天","连续实际灰云与双视觉模型一致")
    if valid_sensor:
        for label in metadata.get("time",[]):
            if label=="夜晚" and lidar.get("night_visual"):
                add("time",label,"连续标定源时段与原始相机亮度")
            if label=="白天" and count(lambda o:o.get("sky",0)>=.06 and (o.get("sky_value") or 0)>=130)>=3:
                add("time",label,"连续标定源时段与可见天空亮度")
        for label in metadata.get("weather",[]):
            if label=="雨天" and (rain_supported or wet_supported and wet_cues>=1) and road_visible>=3:
                add("weather",label,"连续源天气和视觉降雨/湿滑证据")
            elif label=="晴天" and not rain_supported and wet_cues<=1 and (
                supported("weather",{"晴天"},.5) or
                ("晴天" in context.get("candidate",{}).get("weather",[]) and sky_visible>=3 and not wet_supported) or
                count(lambda o:o.get("sky_blue",0)>=.15 and o.get("sky",0)>=.05)>=3):
                add("weather",label,"连续源天气与天空颜色或视觉模型一致")
            elif label=="晴天" and verified.get("time")==["白天"] and not rain_supported and wet_cues==0 and (
                count(lambda o:o.get("sky",0)>=.08 and o.get("gray_sky",0)>=.85 and o.get("sky_blue",0)<=.05)>=4 or
                len(ranked_support("weather",{"阴天"}))==2 and min(ranked_support("weather",{"阴天"}))>=.75 and
                count(lambda o:o.get("sky",0)>=.06 and o.get("sky_blue",0)<=.06)>=4):
                add("weather","阴天","双视觉模型与连续可见低蓝度天空")
            elif label in ("阴天","雪天","雾天") and supported("weather",{label},.5):
                add("weather",label,"连续源天气与独立视觉证据一致")
        for label in metadata.get("scene",[]):
            if road_visible<3:continue
            context_labels=set(context.get("candidate",{}).get("scene",[]))|set(context.get("agreed",{}).get("scene",[]))
            related={"城市道路","城市快速路","小区","桥梁","高架"} if label=="城市道路" else {label}
            if supported("scene",{label},.5) or bool(related & context_labels) or (
                label=="城市道路" and count(lambda o:o.get("building",0)>=.06 and o.get("sidewalk",0)>=.004)>=3) or (
                label=="高速公路" and count(lambda o:o.get("building",0)<=.08 and o.get("road",0)>=.10 and
                    (o.get("guardrail_fraction",0)>.005 or o.get("barrier_fraction",0)>.005))>=3) or (
                label=="乡村道路" and count(lambda o:o.get("vegetation",0)>=.20 and o.get("building",0)<=.05)>=3):
                add("scene",label,"连续源道路类别与视觉场景/分割")
    if road_visible>=4:
        if (wet_supported or valid_sensor and "雨天" in metadata.get("weather",[]) and
            "湿滑路面" in context.get("candidate",{}).get("road_surface",[])) and (
            rain_supported or wet_cues>=1 or valid_sensor and "雨天" in metadata.get("weather",[])):
            add("road_surface","湿滑路面","道路分割、湿滑视觉模型与降雨证据")
        elif not wet_supported and not rain_supported and wet_cues==0 and (
            dry_supported and (count(lambda o:(o.get("road_luma") or 0)>=65)>=4 or supported("road_surface",{"干燥路面"},.875)) or
            valid_sensor and "晴天" in metadata.get("weather",[]) and not set(context.get("candidate",{}).get("road_surface",[])) & {"湿滑路面","积水"} and
            len(ranked_support("road_surface",{"干燥路面"}))==2 and min(ranked_support("road_surface",{"干燥路面"}))>=.625):
            add("road_surface","干燥路面","连续可见路面与两模型干燥候选及源天气")
    ego=lidar.get("ego_geometry") or {}
    pairs=[o["lane_pair"] for o in observations if o.get("lane_pair")]
    curved=sum(abs(p["left"])>=20 and abs(p["right"])>=20 and p["left"]*p["right"]>0 for p in pairs)
    straight_pairs=sum(abs(p["left"])<20 and abs(p["right"])<20 for p in pairs)
    visible_junction=count(lambda o:o.get("junction_arms",0)>=.65 or o.get("crosswalk",0)>=150)
    if road_visible>=4 and visible_junction==0:
        if straight_pairs>=3 and curved==0 and (dual("road_shape","直路") or count(lambda o:o.get("straight"))>=4 and max(ranked_support("road_shape",{"直路"}),default=0)>=.75):
            add("road_shape","直路","连续相机直车道边界与独立视觉模型")
        if curved>=3 and straight_pairs==0 and dual("road_shape","弯道"):
            add("road_shape","弯道","双视觉模型与连续两侧车道同向曲率")
    if valid_sensor and ego and road_visible>=3:
        if ego["distance_m"]>=18 and ego["heading_range_deg"]<=3 and ego["max_lateral_residual_m"]<=.35 and curved==0 and (
            ego["heading_range_deg"]<=1.5 and ego["max_lateral_residual_m"]<=.20 and ego["distance_m"]>=20 and road_visible>=4 or
            straight_pairs>=2 or supported("road_shape",{"直路"},.5) or count(lambda o:o.get("straight"))>=3 or
            visible_junction==0 and not supported("road_shape",{"弯道","直弯组合"},.5)):
            add("road_shape","直路","自车连续低曲率、相机车道几何和可见道路",ego["frames"],{"ego_geometry":ego})
        if ego["distance_m"]>=18 and ego["heading_range_deg"]>=8 and abs(ego["heading_change_deg"])>=7 and curved>=2 and visible_junction==0:
            add("road_shape","直弯组合" if straight_pairs>=2 else "弯道","自车连续转向与两侧车道同向曲率",ego["frames"],{"ego_geometry":ego})
    if road_visible>=3:
        area=lidar.get("metadata_raw",{}).get("Area")
        red_tracks=summary.get("proof",{}).get("traffic_sign",{}).get("红绿灯",[])
        persistent_signal=len({i for t in red_tracks for i in t.get("frames",[])})>=5
        if persistent_signal and road_visible>=4 and count(lambda o:o.get("junction_arms",0)>=.5)>=2 and count(lambda o:o.get("crosswalk",0)>=100)>=2:
            add("junction","路口","相机连续交通信号、横道及分支道路分割")
        if valid_sensor and area in ("city_road","city_cross") and persistent_signal and road_visible>=4 and count(
            lambda o:o.get("junction_arms",0)>=.5)>=2 and (count(lambda o:o.get("crosswalk",0)>=100)>=2 or count(lambda o:o.get("signal",0)>=100)>=3):
            add("junction","路口","连续相机交通信号轨迹、横道或分支路面分割与城市道路标注")
        elif valid_sensor and area=="city_cross" and (visible_junction>=2 or
            "红绿灯" in verified.get("traffic_sign",[]) and count(lambda o:o.get("signal",0)>=30)>=2) and (
            "红绿灯" in verified.get("traffic_sign",[]) or count(lambda o:o.get("crosswalk",0)>=150)>=2 or supported("junction",{"路口","十字路口","T型路口"},.5)):
            add("junction","路口","源路口标注、标志/信号与道路结构")
        elif valid_sensor and area in ("highway","city_road","country","rural_road") and (
            visible_junction==0 or area=="highway" and count(lambda o:o.get("crosswalk",0)>=75)==0 and
            count(lambda o:o.get("barrier_fraction",0)>.005 or o.get("guardrail_fraction",0)>.005)>=3
        ) and len(observations)>=5 and road_visible>=4 and (
            "直路" in verified.get("road_shape",[]) or count(lambda o:o.get("straight"))>=3 or
            area=="highway" and ego and ego.get("heading_range_deg",99)<=3) and "红绿灯" not in verified.get("traffic_sign",[]) and (
            not supported("junction",{"路口","十字路口","T型路口","环岛"},.5)):
            add("junction","无路口","连续标定道路、车道与多帧分割无可见交叉结构")
    for event in lidar.get("events",[]):
        if event.get("rule")=="native_track_lateral_change_camera_match" and valid_sensor and visible_junction==0 and "直路" in verified.get("road_shape",[]) and len(event.get("proof",{}).get("raw_point_support",[]))>=3:
            event["verified"]=True
            event["status"]="verified"
        if event.get("verified") and event.get("status")=="verified":
            label=event.get("label")
            if label:
                add("events",label,"相机轨迹、标定关联和原始雷达支持",event["proof"].get("frames"),{"event":event},True)
    presence=context.get("geometry",{}).get("semantic_presence") or {}
    marker=summary.get("static_obstacle_observations") or {}
    diagnostics=marker.get("diagnostics") or {}
    full=diagnostics.get("sampled_frames")==summary.get("frames") and summary.get("frames",0)>=10
    if full and road_visible>=4:
        sign_pixels=presence.get("traffic_sign",[])
        if not verified.get("traffic_sign") and len(sign_pixels)>=5 and all(o["pixels"]<8 for o in sign_pixels) and summary.get("negative_checks",{}).get("plausible_sign")==0 and diagnostics.get("plausible_sign")==0:
            add("traffic_sign","无交通标志","完整逐帧专用检测及开放词汇检测、独立语义分割均无可见标志证据",extra={"semantic_presence":sign_pixels,"detector_diagnostics":diagnostics})
        static_pixels=presence.get("static_obstacles",[])
        if not verified.get("static_obstacles") and len(static_pixels)>=5 and all(o["pixels"]<60 for o in static_pixels) and diagnostics.get("plausible_static")==0:
            add("static_obstacles","无障碍物","完整逐帧开放词汇检测与独立道路障碍物分割均无可见障碍",extra={"semantic_presence":static_pixels,"detector_diagnostics":diagnostics})
    # A negative is reserved for complete multi-source coverage and stable
    # measured conditions. Ambiguous clips remain pending for review.
    assessment=lidar.get("event_assessment") or {}
    front_counts=assessment.get("camera_front_vehicle_counts") or []
    motions=summary.get("motion_candidates",[])
    if valid_sensor and summary.get("frames",0)>=20 and not verified.get("events") and not lidar.get("events") and not lidar.get("motion_risk") and road_visible>=4 and not any(
        t.get("label") in ("行人","两轮车") for t in motions):
        speeds=lidar.get("ego_speed_mps") or []
        track_assessed=assessment.get("relative_motion_assessed") or (
            len(front_counts)==summary["frames"] and max(front_counts,default=99)<=2 and not motions)
        if track_assessed and len(speeds)>=summary["frames"]-1 and max(speeds)-min(speeds)<=3.0 and not supported("events",{"行人横穿","非机动车横穿","车辆超车","车辆变道","拥堵缓行","排队等待"},.5):
            add("events","无事件","完整相机目标轨迹、雷达相对运动与稳定自车运动未支持已定义交通事件",extra={"ego_speed_mps":speeds,"event_assessment":assessment})
    context["context_fusion_policy"]=POLICY
    context["fusion_evidence"]=evidence
    return verified


ADJUDICATION_POLICY = "clip-evidence-adjudication-v1"


def adjudicate(summary,context,verified,manual):
    """Record why independent physical observations resolve specific conflicts."""
    import clip_evidence as E
    obs=context.get("geometry",{}).get("observations",[])
    lidar=context.get("lidar_events") or {}
    metadata=lidar.get("metadata_raw",{})
    runs=context.get("runs",[])
    source_valid=lidar.get("source_frame_count")==summary.get("frames") and len(lidar.get("metadata_sources",[]))==summary.get("frames")
    def count(predicate):return sum(bool(predicate(o)) for o in obs)
    def votes(dim):return [E.stable_vote(r,dim) for r in runs]
    resolved={}
    def reject(dim,alternatives,method):
        if dim in manual:return
        candidates=set(context.get("candidate",{}).get(dim,[])) | {v for v in votes(dim) if v} | set(context.get("geometry",{}).get("proposals",{}).get(dim,[]))
        for label in candidates & set(alternatives) - set(verified.get(dim,[])):
            resolved.setdefault(dim,{})[label]=dict(method=method,winning=verified.get(dim,[]),
                frames=[o["frame"] for o in obs],model_votes=votes(dim))
    weather=verified.get("weather",[])
    daylight=verified.get("time")==["白天"]
    if daylight and weather==["阴天"] and count(lambda o:o.get("sky",0)>=.08 and o.get("gray_sky",0)>=.85 and o.get("sky_blue",0)<=.05)>=4:
        if votes("weather")==["阴天","阴天"]:
            reject("weather",{"晴天","晴间多云"},"连续实际灰云区域与双模型一致，源 sunny 不明确表示云量")
    if daylight and weather==["晴天"] and count(lambda o:o.get("sky",0)>=.08 and o.get("sky_blue",0)>=.15)>=3:
        if "晴天" in votes("weather") and (source_valid and metadata.get("Weather")=="sunny" or votes("weather")==["晴天","晴天"]):
            reject("weather",{"阴天"},"连续可见蓝天、晴天视觉证据及同源天气")
    if weather==["雨天"] and source_valid and metadata.get("Weather")=="rainy" and count(lambda o:o.get("wiper"))>=2 and set(verified.get("road_surface",[])) & {"湿滑路面","积水"}:
        reject("weather",{"晴天","阴天","晴间多云"},"源降雨标注、连续雨刷及湿滑路面一致")
    if source_valid and verified.get("time")==["夜晚"] and metadata.get("Time")=="night" and lidar.get("night_visual"):
        reject("time",{"白天"},"源时段及原始相机夜间亮度一致")
    if source_valid and verified.get("time")==["白天"] and metadata.get("Time")=="day" and count(lambda o:o.get("sky",0)>=.06 and (o.get("sky_value") or 0)>=150)>=3:
        reject("time",{"夜晚"},"源时段及连续可见明亮天空一致")
    pairs=[o["lane_pair"] for o in obs if o.get("lane_pair")]
    ego=lidar.get("ego_geometry") or {}
    if verified.get("road_shape")==["直路"] and source_valid and ego.get("heading_range_deg",99)<=3 and ego.get("max_lateral_residual_m",99)<=.35 and (
        sum(abs(p["left"])<20 and abs(p["right"])<20 for p in pairs)>=3 or count(lambda o:o.get("straight"))>=4):
        reject("road_shape",{"弯道","直弯组合"},"标定自车低曲率与连续直车道几何一致")
    if verified.get("road_shape") in (["弯道"],["直弯组合"]) and source_valid and ego.get("heading_range_deg",0)>=8 and sum(abs(p["left"])>=20 and abs(p["right"])>=20 and p["left"]*p["right"]>0 for p in pairs)>=2:
        reject("road_shape",{"直路"},"自车连续转向与双侧车道边界曲率一致")
    if "路口" in verified.get("junction",[]) and "红绿灯" in verified.get("traffic_sign",[]) and count(lambda o:o.get("crosswalk",0)>=100)>=2 and count(lambda o:o.get("junction_arms",0)>=.5)>=2:
        reject("junction",{"无路口"},"实际连续交通信号、横道和交叉道路几何")
    for dim,negative in (("events","无事件"),("traffic_sign","无交通标志"),("static_obstacles","无障碍物"),("junction","无路口")):
        if negative not in verified.get(dim,[]) and verified.get(dim) and (dim in context.get("proof",{}) or dim in summary.get("proof",{})):
            if dim!="junction":reject(dim,{negative},"同一版本的正向目标或事件证据")
    context["resolved_conflicts"]=resolved
    context["adjudication_policy"]=ADJUDICATION_POLICY
    return resolved
