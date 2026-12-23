"""Mine review candidates from aligned Clip tracks. No publication of labels."""
from collections import defaultdict
from itertools import combinations

VERSION = "traffic-candidates-2"
TITLES = {
    "pr_ahead_car": "前方多行人",
    "rd_ahead_car": "前方多骑行者",
    "pr_between_nearby_car": "车间行人横移",
    "motorcycle_back_veh": "夜间摩托车与前车",
    "back_truck": "前方货车",
    "following_truck": "持续跟随前方货车",
    "motorcycle_depth": "夜间远处摩托车前有车辆",
    "urban_turn": "城市道路急弯",
    "near_obstacle": "前方近距离目标",
    "snow_rider": "雪天骑行者",
}
SCENES = {
    "晚上": "nighttime", "夜晚": "nighttime", "夜间": "nighttime",
    "雪天": "falling snow or clearly snow-covered surroundings",
    "下雪": "visible falling snow", "雨天": "rain, road spray or rain on the windshield",
    "白天": "daylight", "雾天": "outdoor fog obscuring the road",
}


def verify_scene(images, rows, condition, verifier):
    """Only assess lighting/weather on entire frames with object evidence."""
    if len(images) != len(rows):
        raise ValueError("scene batch alignment")
    prompt = ("Assess the entire outdoor scene. A: clearly shows " + SCENES[condition] +
              ". B: inconsistent conditions. C: unclear, tunnel or indoor. Answer A, B or C.")
    for image, row in zip(images, rows):
        if not row:
            continue
        view = image.copy()
        view.thumbnail((1024, 1024))
        support = float(verifier.verify(view, prompt))
        if not .65 <= support <= 1:
            row.clear()
        else:
            for hit in row:
                hit.update(scene_condition=condition, scene_support=round(support, 5))


def candidates(tracks, time_label):
    """Image-plane retrieval only. Require repeated support from the same tracks."""
    by_frame = defaultdict(list)
    for tid, track in enumerate(tracks):
        for det in track:
            x, y, u, v = det["box"]
            by_frame[det["frame"]].append((tid, det.get("raw_label"), x, u, v, v-y))
    evidence = defaultdict(list)
    for index in sorted(by_frame):
        items = by_frame[index]
        cars = [a for a in items if a[1] in ("car", "bus", "truck")]
        front = [a for a in items if .30 <= (a[2]+a[3])/2 <= .70 and a[4] >= .40]
        for code, labels, need in (
            ("pr_ahead_car", ("person",), "行驶走廊内的行人数量"),
            ("rd_ahead_car", ("bicycle", "motorcycle"), "骑行状态及行驶走廊"),
        ):
            # Do not combine a far-away sidewalk track with a nearby crossing.
            group = [a for a in front if a[1] in labels and a[5] >= .05
                     and abs((a[2]+a[3])/2-.5) <= min(.2, max(.08, a[4]-.45))]
            if code == "rd_ahead_car":
                group = [a for a in group if any(d["frame"] == index and d.get("rider_support")
                                                  for d in tracks[a[0]])]
            for a, b in combinations(group, 2):
                if min(a[5], b[5]) >= .5*max(a[5], b[5]) and abs(a[4]-b[4]) <= .1:
                    evidence[code, need, a[0], b[0]].append((index, {a[0], b[0]}, None))
        for tid, kind, x, u, bottom, height in front:
            if kind == "truck" and height >= .16 and x-.025 <= .5 <= u+.025:
                evidence["back_truck", "跟车关系及车辆类型", tid].append((index, {tid}, None))
            if kind == "motorcycle" and time_label == "夜晚" and height <= .16:
                for cid, _, l, r, base, _ in cars:
                    if l <= (x+u)/2 <= r and base < bottom:
                        evidence["motorcycle_back_veh", "实际距离及前后关系", tid, cid].append(
                            (index, {tid, cid}, None))
            if kind == "person":
                for left, right in combinations(sorted(cars, key=lambda a: a[2]), 2):
                    gap = right[2]-left[3]
                    if (min(left[5], right[5]) >= .14 and .02 < gap <= .32
                            and left[3] <= (x+u)/2 <= right[2]
                            and abs(bottom-left[4]) < .20 and abs(bottom-right[4]) < .20):
                        fraction = ((x+u)/2-left[3])/gap
                        evidence["pr_between_nearby_car", "距离、横穿轨迹与自车运动", tid,
                                 left[0], right[0]].append((index, {tid,left[0],right[0]}, fraction))
    result = []
    for key, observations in evidence.items():
        code, need = key[:2]
        for a, b, c in zip(observations, observations[1:], observations[2:]):
            common = a[1] & b[1] & c[1]
            if c[0]-a[0] > 3 or len(common) < (2 if code in ("pr_ahead_car", "rd_ahead_car") else 1):
                continue
            if code == "pr_between_nearby_car" and not (
                    abs(c[2]-a[2]) >= .3 and (c[2]-b[2])*(b[2]-a[2]) > 0):
                continue
            result.append(dict(code=code, title=TITLES[code], frames=[a[0], b[0], c[0]], tracks=sorted(common),
                               status="review", needs=need))
            break
    return result


def _observations(context):
    """Only align calibrated ranges by exact frame, raw class and detection box."""
    data=context.get("lidar_events") or {}
    lookup={}
    if data.get("state")=="raw_lidar_calibrated":
        for row in data.get("camera_object_ranges",[]):
            d=row["range_m"]
            if 0 < d <= 250 and row["points"] >= 5 and 0 <= row["depth_iqr_m"] <= max(2.,d*.18):
                key=(row["frame"],row["label"],tuple(row["box"]))
                lookup[key]=d
    return lookup


def _runs(frames, minimum):
    run=[]
    for i in sorted(set(frames)):
        if run and i!=run[-1]+1:
            run=[]
        run.append(i)
        if len(run)>=minimum:
            return run
    return []


def query_tracks(tracks, context, tags, rule):
    """Compose object, environment, corridor and metric constraints on stable tracks."""
    if set(rule)-{"classes","count","frames","time","weather","scene","corridor",
                  "min_m","max_m","rider","ahead_of"}:
        raise ValueError("unknown scene condition")
    kinds=rule["classes"]
    count=rule.get("count",1)
    duration=rule.get("frames",3)
    left,right=rule.get("corridor",[0,1])
    near,far=rule.get("min_m",0),rule.get("max_m",250)
    if (not isinstance(kinds,list) or not kinds or not all(isinstance(k,str) and k for k in kinds)
            or type(count)!=int or type(duration)!=int or count<1 or duration<1
            or not 0<=left<right<=1 or not 0<=near<far<=250):
        raise ValueError("invalid scene condition")
    for field in ("time","weather","scene"):
        if field in rule and rule[field] not in (tags.get(field) or []):
            return []
    ranges=_observations(context)
    need_depth=any(k in rule for k in ("min_m","max_m","ahead_of"))
    observations=defaultdict(dict)
    others=defaultdict(dict)
    for tid,track in enumerate(tracks):
        for det in track:
            index=det["frame"]
            kind=det.get("raw_label",det.get("label"))
            box=det["box"]
            if not left <= (box[0]+box[2])/2 <= right:
                continue
            depth=ranges.get((index,kind,tuple(box)))
            if need_depth and depth is None:
                continue
            if kind==rule.get("ahead_of"):
                others[index][tid]=(depth,box)
            if kind not in kinds or (rule.get("rider") and not det.get("rider_support")):
                continue
            if not need_depth or near<=depth<=far:
                observations[index][tid]=(depth,box)
    for start in sorted(observations):
        if duration>len(observations):
            break
        window=list(range(start,start+duration))
        if not all(i in observations for i in window):
            continue
        active=set.intersection(*(set(observations[i]) for i in window))
        if rule.get("ahead_of"):
            refs=set.intersection(*(set(others[i]) for i in window))
            def followed(tid):
                for ref in refs-{tid}:
                    for i in window:
                        d,box=observations[i][tid]
                        back,base=others[i][ref]
                        if d<=back+3 or not box[0]<=(base[0]+base[2])/2<=box[2]:
                            break
                    else:
                        return True
                return False
            active={tid for tid in active if followed(tid)}
        if len(active)>=count:
            return [dict(code="custom",title="组合场景",status="review",needs="目标、时段及空间关系",
                         frames=window,tracks=sorted(active),rule=rule)]
    return []


def contextual(tracks, context, time_label=None, labels=None):
    """Supplement visual candidates with sensor evidence; preserve all original hits."""
    lidar=context.get("lidar_events") or {}
    tags=labels if labels is not None else context.get("verified",{})
    tags=tags or {}
    times=tags.get("time") or ([time_label] if time_label else [])
    weather=tags.get("weather") or []
    ranges=_observations(context)
    evidence=defaultdict(list)
    values={}
    by_frame=defaultdict(list)
    for tid, track in enumerate(tracks):
        for det in track:
            box=det["box"]
            i=det["frame"]
            label=det.get("raw_label",det["label"] if "label" in det else "")
            distance=ranges.get((i,label,tuple(box)))
            if "雪天" in weather and label in ("bicycle","motorcycle") and det.get("rider_support"):
                evidence["snow_rider",tid].append(i)
            if distance is None:
                continue
            values[tid,i]=distance
            x=(box[0]+box[2])/2
            if .32<=x<=.68:
                by_frame[i].append((tid,label,box,distance))
                if distance<=1.6 and label in ("car","truck","person","bicycle","motorcycle","bus"):
                    evidence["near_obstacle",tid].append(i)
                if label=="truck" and box[0]<=.5<=box[2] and 3<=distance<=65:
                    evidence["following_truck",tid].append(i)
    if times==["夜晚"]:
        for i,items in by_frame.items():
            for a,kind,box,depth in items:
                if kind!="motorcycle" or depth<30:
                    continue
                for b,label,car,far in items:
                    if label in ("car","truck","bus") and far>depth+3 and car[0]<=(box[0]+box[2])/2<=car[2]:
                        evidence["motorcycle_depth",a,b].append(i)
    output=[]
    for key,indices in evidence.items():
        code=key[0]
        frames=_runs(indices,{"near_obstacle":2,"following_truck":6}.get(code,3))
        if not frames:
            continue
        if code=="following_truck":
            depths=[values[key[1],i] for i in frames]
            if max(depths)-min(depths)>max(5.,min(depths)*.3):
                continue
        output.append(dict(code=code,title=TITLES[code],frames=frames,tracks=list(key[1:]),
                           ranges_m=[[values.get((tid,i)) for i in frames] for tid in key[1:]],
                           status="review",needs={"near_obstacle":"距离标定及制动信号，不推定 AEB 触发",
                           "snow_rider":"降雪、积雪和骑行状态","following_truck":"同车道和持续行驶",
                           "motorcycle_depth":"时段、同车道及深度关联"}[code]))
    geo=lidar.get("ego_geometry") or {}
    if ("城市道路" in tags.get("scene",[]) and len(geo.get("frames",[]))>=5
            and 15<=geo.get("distance_m",0)<=150 and abs(geo.get("heading_change_deg",0))>=45
            and geo.get("max_lateral_residual_m",0)>=3):
        output.append(dict(code="urban_turn",title=TITLES["urban_turn"],frames=geo["frames"],
                           status="review",tracks=[],needs="道路曲率及路口转向区分"))
    return output
