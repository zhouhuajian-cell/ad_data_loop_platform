"""Bounded Chinese scene compiler. Plans contain data only, never executable expressions."""
import re
import unicodedata
from itertools import combinations,product

if __package__:
    from . import tsr_mining, scene_mining as mining
    from .perception_scenarios import TITLES
    from .perception_validation import digest
else:
    import tsr_mining, scene_mining as mining
    from perception_scenarios import TITLES
    from perception_validation import digest

VERSION = "scene-language-1.0-rc1"
# Each alias maps to an existing detector label or to an open-vocabulary prompt.
OBJECTS = {
    "truck": "大货车|货车|重卡|卡车|大卡车|货运车|大车",
    "bus": "公交车|大巴车|客车|巴士", "car": "小汽车|汽车|轿车|小车",
    "person": "行人|路人|行走的人", "motorcycle": "摩托车|摩托|摩托骑手",
    "bicycle": "自行车|单车|脚踏车", "speed_bump": "减速带|减速丘|减速坎",
    "forklift": "叉车|叉式起重车|铲车式叉车", "traffic cone": "锥桶|锥筒|路锥|雪糕筒",
    "water filled road barrier": "水马|注水隔离墩|注水围挡", "bollard": "路桩|防撞柱|隔离桩",
    "road debris": "道路落物|道路散落物|散落物|抛洒物", "dog": "狗|犬",
    "cat": "猫", "cow": "牛", "horse": "马匹", "bird": "鸟", "train": "火车",
    "excavator": "挖掘机", tsr_mining.LABEL: "|".join(tsr_mining.ALIASES),
    "rider": "骑行者|骑车人|骑行", "vehicle": "机动车|车辆",
    "road fork":"大角度分叉|道路分叉|分叉路口","crosswalk":"斑马线|人行横道",
    "road construction":"道路施工|施工区","traffic light":"红绿灯|信号灯",
    "construction vehicle":"施工车辆|施工机械","electric scooter":"电动车|电瓶车",
}
TAG_ALIASES = {
    "time": {"夜晚":"夜间|晚上|夜里|夜晚|夜景|黑夜", "白天":"白天|日间"},
    "weather": {"雨天":"下雨|雨天|雨中|雨夜|大雨|小雨","雪天":"下雪|雪天|雪夜|雪中",
                "雾天":"雾天|大雾","晴天":"晴天","阴天":"阴天"},
    "scene": {x:x for x in ("隧道","高速公路","城市道路","城市快速路","乡村道路","施工区域",
                             "小区","地下停车场","桥梁","高架","加油站","充电站","郊外道路")},
    "junction": {"十字路口":"十字路口","路口":"路口|交叉口"},
    "road_surface": {"湿滑路面":"湿滑路面|路面湿滑","干燥路面":"干燥路面"},
    "road_shape": {"弯道":"弯道","直路":"直路"},
    "events": {x:x for x in ("拥堵缓行","排队等待","自车停车","行人横穿","跟车减速","车辆超车")},
    "static_obstacles": {x:x for x in ("护栏","隔离设施","施工牌","隔离墩")},
}
STATIC = {"traffic cone":"锥桶","bollard":"路桩","speed_bump":"减速带","forklift":"叉车",
          "water filled road barrier":"水马","road debris":"散落物"}
TRACKED={"person","car","truck","bus","rider","vehicle","motorcycle","bicycle",
         "dog","cat","horse","bird","cow","train"}
PRESETS = {v:k for k,v in TITLES.items()}
PRESETS.update({"车间行人横穿":"pr_between_nearby_car","行人从车缝中穿出":"pr_between_nearby_car",
                "近距离车之间缝隙行人穿过":"pr_between_nearby_car","行人从两车之间穿过":"pr_between_nearby_car",
                "车辆正前方多行人":"pr_ahead_car","车辆正前方多骑行者":"rd_ahead_car",
                "前方大货车":"back_truck","前面有大货车":"back_truck","前方有货车":"back_truck",
                "前方有大货车":"back_truck","跟随大货车":"following_truck",
                "跟车大货车":"following_truck","鬼探头":"pr_between_nearby_car"})
FILL = r"请帮我|帮我|麻烦|搜索|筛选|检索|寻找|挖掘|查找|找出|提取|找一下|我想要|我需要|给我|出现了?|包含|可以看到|画面中|道路上|路上|场景|片段|视频|数据|clip|一辆|一台|一个|一名|[有的在时找请把，,。？?、；;：:\s]"
NEG = r"排除|不要|没有|不含|不包括|不能有|无"
NUM = r"(\d+(?:\.\d+)?)"


def _patterns(groups):
    return {alias:value for value,words in groups.items() for alias in words.split("|")}


def _extract(text, aliases):
    matches=[]
    def take(m):
        matches.append(aliases[m.group()])
        return " "
    return matches,re.sub("|".join(map(re.escape,sorted(aliases,key=len,reverse=True))),take,text)


def _branch(text):
    original=text
    text=text.replace("雨夜","夜晚雨天").replace("雪夜","夜晚雪天").replace("夜间下雨","夜晚雨天")
    text=re.sub(r"^(?:请帮我|帮我|请|找出|找一下|找|挖掘|搜索|查找|筛选|我想要|我需要)+","",text)
    text=re.sub(r"(?:的|场景|视频|片段|数据|clip)+$","",text)
    text=re.sub(r"^(?:全部|所有)(?:的)?(?=道路|交通|tsr|路牌|traffic sign)", "", text)
    opts=dict(tags={},targets=[],exclude=[],relation="",rule={},preset="",open="",front=False)
    if re.search(r"(?<!\d)[-−]\d|不是|不需要|禁止|不出现|排除.*(?:和|与|以及)|不含.*(?:和|与|以及)",text):
        raise ValueError("请将排除条件和数值范围分别写明")
    if original in PRESETS:
        opts["preset"]=PRESETS[original]
        return opts
    if text in PRESETS:
        opts["preset"]=PRESETS[text]
        return opts
    if re.search(r"不超过|至少|不小于|超过|小于|大于|低于|高于",text):
        text=re.sub(r"(不超过|至少|不小于|超过|小于|大于|低于|高于)"+NUM+"米",
                    lambda m:m[2]+"米"+("以内" if m[1] in ("不超过","小于","低于") else "以上"),text)
    aliases=_patterns(OBJECTS)
    for key in OBJECTS:
        aliases[key]=key
    def exclude(m):
        opts["exclude"].append(aliases[m[1]])
        return " "
    text=re.sub("(?:"+NEG+")("+ "|".join(map(re.escape,sorted(aliases,key=len,reverse=True)))+")",exclude,text)
    if re.search(NEG+r"|不是|除了|且非|不出现|非雨|非雪",text):
        raise ValueError("无法明确排除范围，请使用“排除货车”等单目标条件")
    text=text.replace("分叉路口","道路分叉")
    text=re.sub(r"高速(?!公路)","高速公路",text)
    for field,values in TAG_ALIASES.items():
        keys,text=_extract(text,_patterns(values))
        if keys:
            if len(set(keys))!=1:
                raise ValueError("同一维度条件冲突，请用“或者”分开描述")
            opts["tags"][field]=keys[0]
    rem=re.sub(FILL,"",text)
    if rem in PRESETS and not opts["exclude"]:
        opts["preset"]=PRESETS[rem]
        return opts
    rule=opts["rule"]
    def bound(key,v):
        if key in rule or not 0<float(v)<=10000:
            raise ValueError("重复或无效的数值条件")
        rule[key]=float(v)
        return " "
    text=re.sub(r"ttc\s*(?:小于|低于|<)\s*"+NUM+r"秒?",lambda m:bound("ttc_s",m[1]),text)
    text=re.sub(NUM+r"米?(?:至|到|~|-)"+NUM+r"米",lambda m:bound("min_m",m[1])+bound("max_m",m[2]),text)
    text=re.sub(NUM+r"米(?:内|以内|以下)",lambda m:bound("max_m",m[1]),text)
    text=re.sub(NUM+r"米(?:外|以外|以上)",lambda m:bound("min_m",m[1]),text)
    text=re.sub(r"(?:连续|持续)?(?:至少)?"+NUM+r"秒(?:以上)?",lambda m:bound("min_seconds",m[1]),text)
    text=re.sub(r"(?:连续|持续)?(?:至少)?(\d+)帧(?:以上)?",lambda m:bound("frames",m[1]),text)
    text=re.sub(r"(?:至少)?([二两三四五2-9])(?:个|辆|人|名)",lambda m:bound("count",{"二":2,"两":2,"三":3,"四":4,"五":5}.get(m[1],m[1])),text)
    for k in ("frames","count"):
        if k in rule:
            rule[k]=int(rule[k])
    if rule.get("min_m",0)>rule.get("max_m",250) or re.search(r"\d|[<>]|秒|米内|帧|至少|持续不足|至多|ttc",text):
        raise ValueError("数值条件不明确，请使用“20米以内、持续2秒、连续3帧、TTC小于3秒”")
    text=re.sub(r"(摩托车|货车|自行车|行人|汽车|小车)[，, ]+\1",r"\1",text)
    if re.search("后面|后方|后边|跟着|跟随|前面|前方|前边",text):
        # Read the order before discarding the target nouns.
        pattern="|".join(map(re.escape,sorted(aliases,key=len,reverse=True)))
        spans=list(re.finditer(pattern,text))
        if len(spans)==2:
            between=text[spans[0].end():spans[1].start()]
            if re.search("后面|后方|后边",between):
                opts["relation"]="second_behind"
            elif re.search("前面|前方|前边|跟着|跟随",between):
                opts["relation"]="first_behind"
    leading=re.match(r"[\s,，的在]*(?:自车|车辆)?(?:正?前方|前面|前边)",text)
    if leading:
        opts["front"]=True
        text=text[leading.end():]
    text=text.replace("距离自车","").replace("距离","") if "min_m" in rule or "max_m" in rule else text
    description=text
    targets,text=_extract(text,aliases)
    opts["targets"]=targets
    if len(targets)>3 or set(targets)&set(opts["exclude"]):
        raise ValueError("请指定最多三个同时出现且不互相排除的目标")
    if opts["relation"]:
        text=re.sub("后面|后方|后边|跟着|跟随|前面|前方|前边|持续","",text)
    text=re.sub(r"同时|以及|并且|和|与|且|还有","",text)
    residual=re.sub(FILL,"",text).strip()
    if (len(targets)==1 and not opts["relation"] and
            re.fullmatch("红色|黑色|蓝色|黄色|白色|绿色|橙色|灰色",residual)):
        opts["open"]=re.sub(FILL,"",description)
        targets[:]=[opts["open"]]
    elif residual:
        if targets or rule or opts["exclude"] or len(residual)>40:
            raise ValueError("未识别条件“"+residual[:40]+"”，请拆分查询，避免忽略条件")
        if not re.fullmatch(r"[\w\u4e00-\u9fff]+",residual):
            raise ValueError("请描述要查找的物体")
        opts["open"]=residual if not residual.isascii() else text.strip(" ,，")
        targets.append(opts["open"])
    if not targets and (not opts["tags"] or rule or opts["front"] or opts["exclude"]):
        raise ValueError("请提供明确的目标、环境或事件")
    if len(targets)>1 and "count" in rule:
        raise ValueError("多个目标的数量范围不明确")
    if opts["relation"] and len(targets)!=2:
        raise ValueError("请明确前后两个目标")
    if opts["front"] and targets==["truck"] and not rule and not opts["exclude"]:
        opts.update(preset="back_truck",targets=[],front=False)
    return opts


def plan_scene(query):
    if not isinstance(query,str) or not 1<=len(query.strip())<=160 or not query.isprintable():
        raise ValueError("请输入 1 至 160 字的场景描述")
    q=unicodedata.normalize("NFKC",query).lower().strip(" 。?")
    q=re.sub(r"(?<=\d) +(?=[米帧秒])","",q)
    parts=re.split("或者|或是|或|\\bor\\b",q)
    if len(parts)>4 or any(not s.strip() for s in parts):
        raise ValueError("每次最多四组完整的备选条件")
    branches=[_branch(s.strip()) for s in parts]
    if len(parts)>1 and len({str(b["tags"]) for b in branches})>1 and any(not b["tags"] for b in branches):
        raise ValueError("请为每个备选场景分别写明环境条件")
    static=any(b["open"] or any(t not in TRACKED|{"speed_bump"} for t in b["targets"]) for b in branches)
    verify=any(b["relation"] or b["preset"] or b["front"] for b in branches)
    data=dict(version=VERSION,query=q,branches=branches,review_only=True,
              recommended="ground" if static else "vote" if verify else "evidence")
    if any(tsr_mining.LABEL in b["targets"]+b["exclude"] for b in branches):
        data.update(tsr_route=tsr_mining.contract(),recommended="ground")
    return dict(data,plan_id=digest(data))


def _kind(d):
    return d.get("raw_label") or d["label"]


def _is(d,target):
    if target=="rider":
        return _kind(d) in ("bicycle","motorcycle") and d.get("rider_support")
    if target=="vehicle":
        return _kind(d) in ("car","bus","truck")
    return _kind(d)==target


def _common(clip,branch,stats):
    tags=clip["tags"]
    for field,value in branch["tags"].items():
        if not tags.get(field):
            stats.add("missing_"+field)
            return False
        if value not in tags[field]:
            return False
    for label in branch["exclude"]:
        if any(_is(d,label) for t in clip["tracks"] for d in t) or STATIC.get(label) in tags.get("static_obstacles",[]):
            return False
    return True


def _relation(a,b):
    """a follows b in ego coordinates. Pixels are only a review proxy."""
    if all("x_m" in d and "y_m" in d for d in (a,b)):
        return "metric" if 0<a["x_m"]<b["x_m"] and abs(a["y_m"]-b["y_m"])<=2 else None
    if all("range_m" in d for d in (a,b)) and a["range_m"]>=b["range_m"]:
        return None
    l,_,r,y=a["box"]
    u,_,v,z=b["box"]
    if abs((l+r-u-v)/2)<=max(.08,(r-l+v-u)/2) and y>z:
        return "image_proxy"


def _match(clip,b,stats):
    if not _common(clip,b,stats):
        return []
    if b["preset"]:
        return mining.mine_events(clip,dict(code=b["preset"]))
    rule=b["rule"]
    targets=b["targets"]
    observed=[i for i,f in enumerate(clip["frames"]) if f.get("readable") and f.get("source_sha256")]
    if not observed:
        stats.add("missing_frames")
        return []
    if not targets:
        return [mining._event(clip,"environment",observed,[],"复核环境标签及其出现区间",0,0)]
    if "min_seconds" in rule and not clip.get("times"):
        stats.add("missing_time")
        return []
    if any(k in rule for k in ("min_m","max_m","ttc_s")):
        field="longitudinal_ttc_s" if "ttc_s" in rule else "range_m"
        if not any(field in d and _is(d,targets[0]) for t in clip["tracks"] for d in t):
            stats.add("missing_metric")
            return []
    if len(targets)==1 and not b["front"] and targets[0] not in ("vehicle","rider") and "count" not in rule:
        name=targets[0]
        spec=dict(classes=[name],frames=1 if name not in TRACKED else 3,max_gap=1)
        spec.update(rule)
        if name=="speed_bump":
            spec["code"]="speed_bump"
            spec["max_gap"]=0
        events=mining.mine_events(clip,spec)
        if not events and not rule and STATIC.get(name,name) in clip["tags"].get("static_obstacles",[]):
            events=[mining._event(clip,"static_tag",observed,[],"仅有片段标签，需核对位置",0,0)]
        return events
    # Join by frame AND track identity. Do not stitch a succession of distinct objects.
    groups=[]
    for name in targets:
        group={}
        for tid,track in enumerate(clip["tracks"]):
            dets={d["frame"]:d for d in track if _is(d,name) and
                  (not b["front"] or .25<=(d["box"][0]+d["box"][2])/2<=.75)}
            if dets:
                group[tid]=dets
        groups.append(group)
    count=rule.get("count",1)
    if count>1:
        groups*=count
    if any(not group for group in groups):
        return []
    if count>1:
        pairs=combinations(groups[0],count)
    else:
        pairs=product(*groups)
    result=[]
    for n,ids in enumerate(pairs):
        if n>=4096:
            stats.add("combination_limit")
            break
        if len(set(ids))!=len(ids):
            continue
        tracks=[g[k] for g,k in zip(groups,ids)]
        common=sorted(set(observed).intersection(*tracks))
        seq=[]
        for i in common:
            rows=[t[i] for t in tracks]
            if any(any(k in rule and not ok for k,ok in (
                ("min_m",d.get("range_m",-1)>=rule.get("min_m",0)),
                ("max_m",d.get("range_m",float("inf"))<=rule.get("max_m",250)),
                ("ttc_s",d.get("longitudinal_ttc_s",float("inf"))<rule.get("ttc_s",0)))) for d in rows):
                continue
            evidence="center_proxy" if b["front"] else "tracks"
            if b["relation"]:
                evidence=_relation(*(rows if b["relation"]=="first_behind" else rows[::-1]))
                if not evidence:
                    continue
            seq.append(dict(frame=i,evidence=evidence))
        for run in mining._runs(seq):
            frames=[x["frame"] for x in run]
            if len(frames)<rule.get("frames",3):
                continue
            if "min_seconds" in rule:
                ts=clip["times"]
                if ts[frames[-1]]-ts[frames[0]]<rule["min_seconds"] or any(ts[i]-ts[i-1]>1 for i in frames[1:]):
                    continue
            sources=sorted({x["evidence"] for x in run})
            e=mining._event(clip,"custom",frames,list(ids),"复核目标身份、相对位置和运动",3,3)
            result.append(dict(e,routes=sources))
            if len(result)>=64:
                stats.add("candidate_limit")
                return result
    return result


def language_events(clip,plan,stats=None):
    stats=set() if stats is None else stats
    events=[]
    for i,b in enumerate(plan["branches"]):
        for event in _match(clip,b,stats):
            event.update(query=plan["plan_id"],branch=i)
            events.append(event)
    return events
