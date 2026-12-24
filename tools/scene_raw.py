"""On-demand Clip evidence, isolated from canonical tags and frozen detector policies."""
import json
import math
from PIL import Image

if __package__:
    from . import scene_language as lang, scene_mining as mining, clip_evidence as ce
    from .perception_validation import digest
else:
    import scene_language as lang, scene_mining as mining, clip_evidence as ce
    from perception_validation import digest

VERSION="scene-raw-1.1"
ENV={
    "time":{"夜晚":"nighttime","白天":"daylight"},
    "weather":{"雨天":"rain falling, rain on windshield and wet road","雪天":"snowfall or a snow-covered road",
               "雾天":"thick fog obscuring the road","晴天":"clear sunny sky","阴天":"overcast dry weather"},
    "scene":dict(zip(("隧道","高速公路","城市道路","城市快速路","乡村道路","施工区域","小区","地下停车场",
                       "桥梁","高架","加油站","充电站","郊外道路"),
                      ("inside a tunnel","freeway","city street","urban expressway","country road",
                       "construction zone","residential neighborhood","underground parking garage",
                       "bridge","elevated road","gas station","EV charging station","suburban road"))),
    "junction":{"十字路口":"four way intersection","路口":"road junction","无路口":"road with no intersection"},
    "road_surface":{"湿滑路面":"wet road surface","干燥路面":"dry road surface"},
    "road_shape":{"弯道":"curved road","直路":"straight road"},
    "static_obstacles":{"护栏":"guardrail","隔离设施":"road barrier","施工牌":"construction sign",
                        "隔离墩":"concrete barrier","无障碍物":"road without barriers or construction signs"}
}
EXTRA={"snow_rider":{"weather":"雪天"},"motorcycle_back_veh":{"time":"夜晚"},
       "motorcycle_depth":{"time":"夜晚"},"urban_turn":{"scene":"城市道路"}}


def fields(plan):
    return {k for b in plan["branches"] for k in {**EXTRA.get(b["preset"],{}),**b["tags"]}}


def infer_environment(images,needed,model):
    tags={}
    gaps={}
    for k in sorted(needed):
        if k not in ENV:
            continue
        choices=ENV[k]
        scores=model.contrast(images,["a dashcam photograph showing "+x for x in choices.values()])
        if len(scores)!=len(images) or any(len(r)!=len(choices) or not all(map(math.isfinite,r)) for r in scores):
            raise ValueError("场景图文证据不完整")
        ranked=sorted(zip((sum(c)/len(images) for c in zip(*scores)),choices),reverse=True)
        margin=ranked[0][0]-ranked[1][0]
        if margin>0:
            tags[k]=[ranked[0][1]]
            gaps[k]=round(margin,6)
    return tags,gaps


def build(row,plan,model,held,counts,base_objects=False):
    """Decode before inference to exclude reserved frames even on renamed inputs."""
    import cv2
    cv2.setNumThreads(1)
    item=mining._unpack(row["payload"])
    paths=item.get("frame_paths") or []
    if not paths or len(paths)>512:
        raise ValueError("原始 Clip 需包含 1 到 512 帧")
    frames=[]
    cache={}
    remaining=144*1024*1024
    def pixels(i):
        return cache[i] if i in cache else ce.read_matching_frame(frames[i])
    for i,path in enumerate(paths):
        im,version,sha=ce.Detector.read_versioned(path)
        if sha in held:
            counts["reserved"]+=1
            return None
        if im is None or not sha:
            counts["unreadable_clips"]+=1
            return None
        h,w=im.shape[:2]
        if im.nbytes<=remaining:
            cache[i]=im
            remaining-=im.nbytes
        gray=cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(48,27))
        detail=cv2.Laplacian(cv2.cvtColor(cv2.resize(im,(320,180)),cv2.COLOR_BGR2GRAY),cv2.CV_32F)
        frames.append(dict(index=i,path=path,source_sha256=sha,source_version=version,readable=True,
                           sharpness=float(detail.var()),
                           height=h,width=w,objects=[],signs=[],luma=float(gray.mean()),sky=float(gray[:10].mean())))
    needed=set() if base_objects else fields(plan)
    sample=sorted({0,len(frames)//2,len(frames)-1})
    tags,gaps={},{}
    if needed:
        images=[Image.fromarray(pixels(i)[:,:,::-1]) for i in sample]
        tags,gaps=infer_environment(images,needed,model)
        counts["environment_frames"]+=len(images)
    targets={t for b in plan["branches"] for t in b["targets"]+b["exclude"]}
    if not base_objects and "speed_bump" in targets:
        model.attach_bumps(frames)
        counts["specialist_frames"]+=len(frames)
    if base_objects or any(b["preset"] for b in plan["branches"]) or targets & lang.TRACKED:
        for i in range(0,len(frames),8):
            group=frames[i:i+8]
            images=[pixels(f["index"]) for f in group]
            hits=model.objects(images)
            if len(hits)!=len(group):
                raise ValueError("目标检测批次不完整")
            for f,im,detections in zip(group,images,hits):
                f["objects"]=detections
                for d in detections:
                    if d["label"] in ce.OBJECTS:
                        d["appearance"]=ce.Detector.appearance(im,d["box"])
            counts["detected_frames"]+=len(group)
    record=dict(row)
    record.update(evidence=mining._pack({"detection":{"frames":frames}}),confirmed=json.dumps(tags),
                  context=None,policy=VERSION)
    if any(set(b["rule"]) & {"min_m","max_m","ttc_s"} or b["preset"] in
           ("motorcycle_depth","following_truck","near_obstacle") for b in plan["branches"]):
        if item.get("native_sensor") and item.get("sensor_root"):
            try:
                from clip_sensor_manifest import has_native_annotations
                from perception_engine import lidar_events
                # Do not read native object truth as a substitute for raw sensor measurements.
                if has_native_annotations(item):
                    counts["missing_calibration"]+=1
                else:
                    measured=lidar_events(item,dict(frames=frames))
                    if measured.get("state")=="raw_lidar_calibrated":
                        record["context"]=mining._pack(dict(lidar_events=measured))
                        counts["calibrated_matches"]+=len(measured["camera_object_ranges"])
                    else:
                        counts["missing_calibration"]+=1
            except (ValueError,OSError,ImportError):
                counts["invalid_calibration"]+=1
        else:
            counts["missing_calibration"]+=1
    clip=mining._record(record)
    for target,f in zip(clip["frames"],frames):
        target["sharpness"]=f["sharpness"]
    clip.update(raw=True,inferred_tags=tags,environment_margins=gaps,
                revision=digest([VERSION,row["src_hash"],model.identity,clip["revision"]]))
    counts["raw_clips"]+=1
    return clip


def supplement(clip,plan,model,counts):
    missing=fields(plan)-{k for k,v in clip["tags"].items() if v}
    valid=[f for f in clip["frames"] if f.get("readable") and f.get("source_sha256")]
    if not missing or not valid:
        return
    sample=sorted({0,len(valid)//2,len(valid)-1})
    images=[Image.fromarray(ce.read_matching_frame(valid[i])[:,:,::-1]) for i in sample]
    tags,margins=infer_environment(images,missing,model)
    clip["tags"].update(tags)
    clip.update(inferred_tags=tags,environment_margins=margins)
    counts["environment_frames"]+=len(images)
    if tags:
        clock=(clip["tags"].get("time") or [None])[0]
        clip["presets"]=mining.scenarios.candidates(clip["tracks"],clock)+mining.scenarios.contextual(
            clip["tracks"],clip["context"],clock,clip["tags"])
