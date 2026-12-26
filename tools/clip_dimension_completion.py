"""Complete all semantic dimensions from observed imagery and aligned trajectories.

'无' means no publishable observation for the dimension. It is distinct from
a verified negative (e.g. '无事件'), even when all source frames were inspected.
"""
from collections import Counter, defaultdict
import math

import clip_evidence as E
from clip_weak_evidence import accepted, record

POLICY = "ten-dimensional-evidence-completion-v1"


def recover(detection, summary, context, verified, manual=(), dense=None):
    observations = dense or context.get("production_recovery", {}).get("geometry_observations") or context.get("geometry", {}).get("observations", [])
    observations = list(observations)
    frames = detection["frames"]
    weak = accepted(context, verified, manual)
    missing = {dim for dim in E.DIMENSIONS if not verified.get(dim) and not weak.get(dim) and dim not in manual}
    proposals = defaultdict(dict)
    runs = context.get("runs", [])
    ego = context.get("lidar_events", {}).get("ego_geometry") or {}

    def match(predicate):
        return [o for o in observations if predicate(o)]

    def model_support(dim, label):
        result = []
        for run in runs:
            rows = run.get("scores", {}).get(dim, [])
            hits = [r for r in rows if r.get("label") == label and r.get("margin",0) >= .002]
            if rows and len(hits) >= max(3, math.ceil(len(rows)*.5)):
                result.append(dict(model=run["model"], frames=[r["frame"] for r in hits], count=len(hits), total=len(rows)))
        return result

    def propose(dim, label, evidence, method, votes=None):
        if dim in missing and len(evidence) >= 2 and dim not in proposals:
            proposals[dim][label] = [dict(method=method,frames=[o["frame"] for o in evidence], observations=evidence, model_votes=votes or [], negative_observed=dim=="junction" and label=="无路口")]

    road=match(lambda o:o.get("road_pixels",0)>=4000)
    sky=match(lambda o:o.get("sky",0)>=.05 and (o.get("sky_value") or 0)>=110)
    blue=match(lambda o:o.get("sky",0)>=.06 and o.get("sky_blue",0)>=.15 and (o.get("sky_value") or 0)>=130)
    gray=match(lambda o:o.get("sky",0)>=.07 and o.get("sky_blue",0)<=.04 and o.get("gray_sky",0)>=.8)
    wiper=match(lambda o:o.get("wiper"))
    dry=match(lambda o:o.get("road_pixels",0)>=4500 and (o.get("road_luma") or 0)>=65 and (o.get("texture") or 0)>=2)
    if "time" in missing:
        if len(sky)>=3 and not set(verified.get("scene",[])) & {"隧道","地下停车场"}:
            propose("time","白天",sky,"连续可见天空和原始图像亮度")
        dark=[dict(frame=f["index"],luma=f["luma"],sky=f["sky"]) for f in frames if f.get("luma",999)<75 and f.get("sky",999)<60]
        if len(dark)>=max(10,int(len(frames)*.8)) and not sky and not set(verified.get("scene",[])) & {"隧道","地下停车场"}:
            propose("time","夜晚",dark,"连续原图亮度及天空区域")
    if "weather" in missing:
        rain=model_support("weather","雨天")
        wet=model_support("road_surface","湿滑路面")
        if rain and wet and len(wiper)>=2 and len(road)>=3:
            propose("weather","雨天",wiper,"真实画面雨刷特征、湿路和天气模型",rain+wet)
        elif len(blue)>=3 and not rain and not wiper:
            propose("weather","晴天",blue,"连续实际蓝天及天空亮度",model_support("weather","晴天"))
        elif len(gray)>=3 and not rain and not wiper:
            propose("weather","阴天",gray,"连续实际灰云及低蓝度天空",model_support("weather","阴天"))
    if "scene" in missing:
        urban=match(lambda o:o.get("building",0)>=.05 and o.get("sidewalk",0)>=.004)
        rural=match(lambda o:o.get("vegetation",0)>=.22 and o.get("building",0)<=.04 and o.get("road",0)>=.09)
        highway=match(lambda o:o.get("road",0)>=.10 and o.get("building",0)<=.08 and (o.get("guardrail_fraction",0)>=.006 or o.get("barrier_fraction",0)>=.006))
        for label,obs in (("城市道路",urban),("乡村道路",rural),("高速公路",highway)):
            votes=model_support("scene",label)
            if len(obs)>=3 and votes:
                propose("scene",label,obs,"连续画面道路、建筑、植被或隔离设施与独立模型",votes)
    if "road_surface" in missing:
        wet=model_support("road_surface","湿滑路面")
        dry_votes=model_support("road_surface","干燥路面")
        rain="雨天" in verified.get("weather",[]) or "雨天" in proposals.get("weather",{})
        wet_vis=match(lambda o:o.get("road_pixels",0)>=4500 and o.get("road_luma") is not None)
        if wet and len(wet_vis)>=4 and (rain or len(wiper)>=2 or len(wet)==2 and not dry_votes):
            propose("road_surface","湿滑路面",wet_vis,"实际可见路面及多帧湿润外观模型",wet)
        elif dry_votes and len(dry)>=3 and not rain and not wet and not wiper:
            propose("road_surface","干燥路面",dry,"连续路面纹理与多帧干燥外观模型",dry_votes)
    straight=match(lambda o:o.get("straight") or (o.get("lane_pair") and abs(o["lane_pair"]["left"])<20 and abs(o["lane_pair"]["right"])<20))
    curves=match(lambda o:o.get("lane_pair") and abs(o["lane_pair"]["left"])>=20 and abs(o["lane_pair"]["right"])>=20 and o["lane_pair"]["left"]*o["lane_pair"]["right"]>0)
    if "road_shape" in missing:
        votes=model_support("road_shape","直路")
        low_curvature=ego.get("distance_m",0)>=15 and ego.get("heading_range_deg",99)<=3 and ego.get("max_lateral_residual_m",99)<=.35
        if not curves and len(straight)>=3 and (votes or low_curvature):
            propose("road_shape","直路",straight,"连续可见车道汇聚及模型或低曲率自车轨迹",votes)
        elif len(curves)>=2 and (model_support("road_shape","弯道") or ego.get("heading_range_deg",0)>=8):
            propose("road_shape","弯道",curves,"连续双侧同向曲率及自车转向或视觉模型",model_support("road_shape","弯道"))
    signals=match(lambda o:o.get("signal",0)>=35)
    crossings=match(lambda o:o.get("crosswalk",0)>=100)
    arms=match(lambda o:o.get("junction_arms",0)>=.55)
    rails=match(lambda o:o.get("guardrail_fraction",0)>=.005 or o.get("barrier_fraction",0)>=.005)
    if "junction" in missing:
        if len(crossings)>=2 and len(signals)>=2 and len(arms)>=2:
            propose("junction","路口",crossings+signals,"可见道路分支、横道与交通信号")
        elif len(road)>=4 and len(rails)>=3 and not signals and not crossings and len(arms)<=1 and (model_support("junction","无路口") or "高速公路" in verified.get("scene",[])):
            propose("junction","无路口",rails,"连续隔离设施和道路可见区域，未见相交道路",model_support("junction","无路口"))
        else:
            for label in ("汇入口","分流区","环岛","十字路口","T型路口"):
                votes=model_support("junction",label)
                if len(votes)==2 and len(arms)>=2:
                    propose("junction",label,arms,"双独立模型与实际分支路面",votes)
    if "static_obstacles" in missing:
        for label,key in (("护栏","guardrail_fraction"),("隔离设施","barrier_fraction")):
            hits=match(lambda o:o.get(key,0)>=.006)
            if len(hits)>=3:
                propose("static_obstacles",label,hits,"连续实际语义分割区域")
    if "traffic_sign" in missing:
        semantic=context.get("geometry",{}).get("semantic_presence",{}).get("traffic_sign",[])
        present={o["frame"] for o in semantic if o.get("pixels",0)>=12}
        for track in E.tracks(frames,E.sign_detections):
            labels=Counter(d["label"] for d in track)
            label,count=labels.most_common(1)[0]
            hits=[d for d in track if d["label"]==label]
            if count<3 or max(d["score"] for d in hits)<.55 or sum(d["score"] for d in hits)/count<.45:
                continue
            if label=="红绿灯" and sum(bool(d.get("lamp")) for d in hits)<2:
                continue
            if len(present.intersection(d["frame"] for d in hits))<2:
                continue
            propose("traffic_sign",label,[dict(frame=d["frame"],box=d["box"],score=d["score"]) for d in hits],"连续实际检测框及独立语义标志像素")
    record(context,proposals)
    return dict(proposals)


def finish(context, verified, manual=()):
    weak=accepted(context,verified,manual)
    context["weak_tags"]=weak
    context["completion_policy"]=POLICY
    pending_sign="traffic_sign" not in manual and context.get("production_recovery",{}).get("sign_review")
    context["no_label"]={dim:dict(value="无",reason="已完成该维度判定，当前无可发布的正向标签或有充分证据的负向标签",policy=POLICY)
                         for dim in E.DIMENSIONS if not verified.get(dim) and not weak.get(dim)
                         and not (pending_sign and dim=="traffic_sign")}
    return weak
