"""Generalized Chinese scene compiler. Plans contain data only, never executable expressions."""
from collections import defaultdict
from itertools import combinations, product
import os
import re
import unicodedata

if __package__:
    from . import tsr_mining, scene_mining as mining, scene_lidar, scene_ego_flow
    from .perception_scenarios import TITLES
    from .perception_validation import digest
else:
    import tsr_mining, scene_mining as mining, scene_lidar, scene_ego_flow
    from perception_scenarios import TITLES
    from perception_validation import digest

VERSION = "scene-language-1.1"
# Each alias maps to an existing detector label or to an open-vocabulary prompt.
OBJECTS = {
    "truck": "大货车|货车|重卡|卡车|大卡车|货运车|大车|厢式货车|泥头车|渣土车|半挂车",
    "bus": "公交车|大巴车|客车|巴士|中巴|大巴",
    "car": "小汽车|汽车|轿车|小车|私家车|出租车|网约车",
    "person": "行人|路人|行走的人|人群|众人|群众|市民|游客|摊贩|多人|有人",
    "motorcycle": "摩托车|摩托|摩托骑手|机车",
    "bicycle": "自行车|单车|脚踏车|共享单车",
    "speed_bump": "减速带|减速丘|减速坎",
    "forklift": "叉车|叉式起重车|铲车式叉车",
    "traffic cone": "锥桶|锥筒|路锥|雪糕筒",
    "water filled road barrier": "水马|注水隔离墩|注水围挡",
    "bollard": "路桩|防撞柱|隔离桩",
    "road debris": "道路落物|道路散落物|散落物|抛洒物",
    "dog": "狗|犬",
    "cat": "猫",
    "cow": "牛",
    "horse": "马匹",
    "bird": "鸟",
    "train": "火车",
    "excavator": "挖掘机",
    tsr_mining.LABEL: "|".join(tsr_mining.ALIASES),
    "rider": "骑行者|骑车人|骑行|两轮车|骑手",
    "vehicle": "机动车|车辆|车流|车队",
    "road fork": "大角度分叉|道路分叉|分叉路口",
    "crosswalk": "斑马线|人行横道",
    "road construction": "道路施工|施工区",
    "traffic light": "红绿灯|信号灯",
    "construction vehicle": "施工车辆|施工机械",
    "electric scooter": "电动车|电瓶车|电动自行车|小电驴",
}
ENGLISH_NAMES = {
    "person": "people/pedestrians",
    "car": "passenger cars",
    "truck": "trucks",
    "bus": "buses",
    "motorcycle": "motorcycles",
    "bicycle": "bicycles",
    "rider": "two-wheeler riders",
    "vehicle": "vehicles",
    "electric scooter": "electric scooters",
    "traffic cone": "traffic cones",
    "water filled road barrier": "water-filled barriers",
    "bollard": "bollards",
    "road debris": "road debris",
    "forklift": "forklifts",
    "excavator": "excavators",
    "speed_bump": "speed bumps",
    "crosswalk": "crosswalks",
    "traffic light": "traffic lights",
    "dog": "dogs",
}
SEMANTIC_GLOSS = (
    (r"打伞|撑伞", "a person clearly holding an open handheld umbrella (roofs, storefront awnings, or roadside market tents alone do not count)"),
    (r"道路拥堵|拥堵|堵车|排队", "dense queued or congested traffic occupying active driving lanes ahead (an open road with a few distant cars or cars merely parked off-road does not count)"),
    (r"停着|停放|违停|临停", "stationary/parked state rather than actively moving in main lane traffic"),
    (r"逆行", "moving against the normal flow of traffic in the wrong direction"),
    (r"变道|加塞", "actively cutting in or changing lanes across lane boundaries"),
    (r"摔倒|倒地", "fallen down or lying on the ground"),
    (r"积水|反光|湿滑", "standing water, puddles, or clear wet specular reflections on the road surface"),
    (r"急刹|急停|急减速|刹车灯|双闪", "a lead vehicle braking sharply or showing visibly illuminated rear red brake lights or hazard lights"),
    (r"鬼探头|冲出|窜出|车缝", "a pedestrian or rider suddenly emerging/darting out from beside or behind an occluding vehicle into the driving lane"),
)
TAG_ALIASES = {
    "time": {"夜晚": "夜间|晚上|夜里|夜晚|夜景|黑夜", "白天": "白天|日间"},
    "weather": {"雨天": "下雨天|下雨|雨天|雨中|雨夜|大雨|小雨|暴雨",
                "雪天": "下雪天|下雪|雪天|雪夜|雪中",
                "雾天": "雾天|大雾|浓雾", "晴天": "晴天", "阴天": "阴天"},
    "scene": {x: x for x in ("隧道", "高速公路", "城市道路", "城市快速路", "乡村道路", "施工区域",
                             "小区", "地下停车场", "桥梁", "高架", "加油站", "充电站", "郊外道路")},
    "junction": {"十字路口": "十字路口", "路口": "路口|交叉口"},
    "road_surface": {"湿滑路面": "湿滑路面|路面湿滑", "干燥路面": "干燥路面"},
    "road_shape": {"弯道": "弯道", "直路": "直路"},
    "events": {x: x for x in ("拥堵缓行", "排队等待", "自车停车", "行人横穿", "跟车减速", "车辆超车")},
    "static_obstacles": {x: x for x in ("护栏", "隔离设施", "施工牌", "隔离墩")},
}
TAG_CONTRADICTIONS = {
    ("junction", "十字路口"): {"无路口"},
    ("junction", "路口"): {"无路口"},
    ("road_shape", "弯道"): {"直路"},
    ("road_shape", "直路"): {"弯道"},
    ("road_surface", "湿滑路面"): {"干燥路面"},
    ("road_surface", "干燥路面"): {"湿滑路面"},
}
STATIC = {"traffic cone": "锥桶", "bollard": "路桩", "speed_bump": "减速带", "forklift": "叉车",
          "water filled road barrier": "水马", "road debris": "散落物"}
TRACKED = {"person", "car", "truck", "bus", "rider", "vehicle", "motorcycle", "bicycle",
           "dog", "cat", "horse", "bird", "cow", "train"}
PRESETS = {v: k for k, v in TITLES.items()}
PRESETS.update({"车间行人横穿": "pr_between_nearby_car", "行人从车缝中穿出": "pr_between_nearby_car",
                "近距离车之间缝隙行人穿过": "pr_between_nearby_car", "行人从两车之间穿过": "pr_between_nearby_car",
                "车辆正前方多行人": "pr_ahead_car", "车辆正前方多骑行者": "rd_ahead_car",
                "前方大货车": "back_truck", "前面有大货车": "back_truck", "前方有货车": "back_truck",
                "前方有大货车": "back_truck", "跟随大货车": "following_truck",
                "跟车大货车": "following_truck", "鬼探头": "pr_between_nearby_car"})
FILL = r"请帮我|帮我|麻烦|搜索|筛选|检索|寻找|挖掘|查找|找出|提取|找一下|我想要|我需要|给我|出现了?|包含|可以看到|画面中|画面里|道路上|马路上|路上|场景|片段|视频|数据|clip|一辆|一台|一个|一名|一位|[有的在时找请把着了过，,。？?、；;：:\s]"
NEG = r"排除|不要|没有|不含|不包括|不能有|无"
NUM = r"(\d+(?:\.\d+)?)"
CN_NUM = {"二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
SCENE_PREDICATES = re.compile(
    r"集中|聚集|一起|扎堆|围拢|成群|密集|拥挤|排队|缓行|拥堵|堵车|逆行|变道|加塞|超车|会车|追尾|碰撞|事故|"
    r"摔倒|倒地|横穿|过马路|穿马路|闯红灯|违停|停放|停着|停在|占道|挡路|打伞|撑伞|推车|牵狗|抱小孩|招手|奔跑|"
    r"改道|封路|积水|反光|泥泞|坑洼|破损|扬尘|起雾|冒烟|起火|亮灯|刹车灯|双闪|转向灯|开门|上下客|装卸|掉落|倾倒|冲出|窜出"
)
CLAUSE_PARTICLES = re.compile(r"[很多少正着了过里外旁边上下中间]|集中|聚集|一起|附近|周围")


def _patterns(groups):
    return {alias: value for value, words in groups.items() for alias in words.split("|")}


def _extract(text, aliases):
    matches = []
    def take(m):
        matches.append(aliases[m.group()])
        return " "
    return matches, re.sub("|".join(map(re.escape, sorted(aliases, key=len, reverse=True))), take, text)


def _parse_int(token):
    if token in CN_NUM:
        return CN_NUM[token]
    return int(token)


def _branch(text):
    original = text
    text = text.replace("雨夜", "夜晚雨天").replace("雪夜", "夜晚雪天").replace("夜间下雨", "夜晚雨天")
    text = re.sub(r"^(?:请帮我|帮我|请|找出|找一下|找|挖掘|搜索|查找|筛选|我想要|我需要)+", "", text)
    text = re.sub(r"(?:的|场景|视频|片段|数据|clip)+$", "", text)
    text = re.sub(r"^(?:全部|所有)(?:的)?(?=道路|交通|tsr|路牌|traffic sign)", "", text)
    opts = dict(tags={}, targets=[], exclude=[], relation="", rule={}, preset="",
                open="", front=False, semantic=False, semantic_hint="")
    if re.search(r"(?<!\d)[-−]\d|不是|不需要|禁止|不出现|排除.*(?:和|与|以及)|不含.*(?:和|与|以及)", text):
        raise ValueError("请将排除条件和数值范围分别写明")
    if original in PRESETS:
        opts["preset"] = PRESETS[original]
        return opts
    if text in PRESETS:
        opts["preset"] = PRESETS[text]
        return opts
    if "前车" in text:
        text = text.replace("前车", "前方车辆")
    if re.search(r"不超过|至少|不小于|超过|小于|大于|低于|高于", text):
        text = re.sub(r"(不超过|至少|不小于|超过|小于|大于|低于|高于)" + NUM + "米",
                      lambda m: m[2] + "米" + ("以内" if m[1] in ("不超过", "小于", "低于") else "以上"), text)
    aliases = _patterns(OBJECTS)
    for key in OBJECTS:
        aliases[key] = key
    def exclude(m):
        opts["exclude"].append(aliases[m[1]])
        return " "
    text = re.sub("(?:" + NEG + ")(" + "|".join(map(re.escape, sorted(aliases, key=len, reverse=True))) + ")", exclude, text)
    if re.search(NEG + r"|不是|除了|且非|不出现|非雨|非雪", text):
        raise ValueError("无法明确排除范围，请使用“排除货车”等单目标条件")
    text = text.replace("分叉路口", "道路分叉")
    text = re.sub(r"高速(?!公路)", "高速公路", text)

    notes = []
    # Extract spatial zones BEFORE tag/object extraction so '人行道' does not split into '人'.
    if re.search(r"路边|路旁|道路两侧|马路边|路侧|人行道|街边|靠边", text):
        opts["rule"]["zone"] = "side"
        opts["semantic"] = True
        notes.append("位于路边或人行道")
        text = re.sub(r"路边|路旁|道路两侧|马路边|路侧|人行道|街边|靠边", " ", text)
    elif re.search(r"马路中间|路中间|道路中央|车道中间", text):
        opts["rule"]["corridor"] = [0.25, 0.75]
        opts["semantic"] = True
        notes.append("位于道路中央")
        text = re.sub(r"马路中间|路中间|道路中央|车道中间", " ", text)

    # Extract conversational crossing/congestion intents before TAG_ALIASES["events"] traps them on empty event tags.
    implied_targets = []
    if re.search(r"行人横穿马路|有人横穿马路|横穿马路|过马路|穿马路|横穿道路", text):
        opts["rule"]["crossing"] = True
        opts["semantic"] = True
        notes.append("横穿马路")
        implied_targets.append("person")
        text = re.sub(r"行人横穿马路|有人横穿马路|横穿马路|过马路|穿马路|横穿道路", " 行人 ", text)
    if re.search(r"道路拥堵|交通拥堵|堵车|车流密集|很多车排队", text):
        opts["semantic"] = True
        opts["rule"]["congestion"] = True
        opts["rule"].setdefault("count", 4)
        opts["rule"].setdefault("corridor", [0.18, 0.82])
        notes.append("道路拥堵排队")
        implied_targets.append("vehicle")
        text = re.sub(r"道路拥堵|交通拥堵|堵车|车流密集|很多车排队", " 车辆 ", text)
    if re.search(r"鬼探头|窜出|冲出", text):
        opts["semantic"] = True
        implied_targets.append("person")

    for field, values in TAG_ALIASES.items():
        keys, text = _extract(text, _patterns(values))
        if keys:
            if len(set(keys)) != 1:
                raise ValueError("同一维度条件冲突，请用“或者”分开描述")
            opts["tags"][field] = keys[0]
    rem = re.sub(FILL, "", text)
    if rem in PRESETS and not opts["exclude"] and not opts["semantic"]:
        opts["preset"] = PRESETS[rem]
        return opts

    rule = opts["rule"]
    def bound(key, v):
        if key in rule or not 0 < float(v) <= 10000:
            raise ValueError("重复或无效的数值条件")
        rule[key] = float(v)
        return " "

    text = re.sub(r"ttc\s*(?:小于|低于|<)\s*" + NUM + r"秒?", lambda m: bound("ttc_s", m[1]), text)
    text = re.sub(NUM + r"米?(?:至|到|~|-)" + NUM + r"米", lambda m: bound("min_m", m[1]) + bound("max_m", m[2]), text)
    text = re.sub(NUM + r"米(?:内|以内|以下)", lambda m: bound("max_m", m[1]), text)
    text = re.sub(NUM + r"米(?:外|以外|以上)", lambda m: bound("min_m", m[1]), text)
    text = re.sub(r"(?:连续|持续)?(?:至少)?" + NUM + r"秒(?:以上)?", lambda m: bound("min_seconds", m[1]), text)
    text = re.sub(r"(?:连续|持续)?(?:至少)?(\d+)帧(?:以上)?", lambda m: bound("frames", m[1]), text)
    text = re.sub(
        r"(?:至少|不少于)?([二两三四五六七八九十]|[2-9]|[1-4]\d|50)(?:个|辆|人|名|台|位|只)(?:以上)?",
        lambda m: (bound("count", _parse_int(m[1])) + (" 行人 " if text[m.end() - (2 if text[max(0, m.end()-2):m.end()]=="以上" else 0) - 1] in ("人", "名", "位") and not re.match(r"\s*(?:行人|路人|人)", text[m.end():]) else "")),
        text,
    )

    # Generalized fuzzy quantifiers & spatial clustering operators.
    fuzzy_count = 0
    if re.search(r"很多|大量|大批|成群结队|成群|一群|大群|密集|众多", text):
        fuzzy_count = max(fuzzy_count, 4)
        opts["semantic"] = True
        if re.search(r"一群|成群|密集", text):
            rule["cluster"] = True
            notes.append("成群密集")
        text = re.sub(r"很多|大量|大批|成群结队|成群|一群|大群|密集|众多", " ", text)
    if re.search(r"多个人|多人|多辆|多个|好几个|好几辆|好几名|好几|几个人|几辆|一排|成排", text):
        fuzzy_count = max(fuzzy_count, 3)
        opts["semantic"] = True
        if re.search(r"多个人|多人|几个人|好几名", text):
            implied_targets.append("person")
        if re.search(r"一排|成排", text):
            notes.append("成排排列")
        text = re.sub(r"多个人|多人|多辆|多个|好几个|好几辆|好几名|好几|几个人|几辆|一排|成排", " ", text)
    if re.search(r"集中在一起|聚集在一起|围在一起|集中|聚集|在一起|扎堆|围拢|拥挤", text):
        rule["cluster"] = True
        fuzzy_count = max(fuzzy_count, 4)
        opts["semantic"] = True
        notes.append("集中聚集在一起")
        text = re.sub(r"集中在一起|聚集在一起|围在一起|集中|聚集|在一起|扎堆|围拢|拥挤", " ", text)

    # Normalize standalone '人' in person contexts (after '人行横道'/'人行道'/'骑车人' are handled).
    text = re.sub(r"(?<!行)(?<!路)(?<!骑车)人(?=们|多|少|站|走|跑|坐|蹲|打伞|撑伞|推车|招手|倒地|摔倒|\s|$)", " 行人 ", text)

    if fuzzy_count and "count" not in rule:
        rule["count"] = fuzzy_count
    for k in ("frames", "count"):
        if k in rule:
            rule[k] = int(rule[k])
    if (rule.get("min_m", 0) > rule.get("max_m", 250)
            or re.search(r"\d|[<>]|秒|米内|米外|帧|至少|不少于|持续不足|不足|至多|最多|超过|小于|大于|低于|高于|ttc", text)):
        raise ValueError("数值条件不明确，请使用“20米以内、持续2秒、连续3帧、TTC小于3秒”")
    text = re.sub(r"(摩托车|货车|自行车|行人|汽车|小车)[，, ]+\1", r"\1", text)
    if re.search("后面|后方|后边|跟着|跟随|前面|前方|前边", text):
        pattern = "|".join(map(re.escape, sorted(aliases, key=len, reverse=True)))
        spans = list(re.finditer(pattern, text))
        if len(spans) == 2:
            between = text[spans[0].end():spans[1].start()]
            if re.search("后面|后方|后边", between):
                opts["relation"] = "second_behind"
            elif re.search("前面|前方|前边|跟着|跟随", between):
                opts["relation"] = "first_behind"
    leading = re.match(r"[\s,，的在]*(?:自车|车辆)?(?:正?前方|前面|前边)", text)
    if leading:
        opts["front"] = True
        text = text[leading.end():]
    text = text.replace("距离自车", "").replace("距离", "") if "min_m" in rule or "max_m" in rule else text
    description = text
    targets, text = _extract(text, aliases)
    for t in implied_targets:
        if t not in targets and not (t == "vehicle" and set(targets) & {"car", "truck", "bus", "vehicle"}):
            targets.append(t)
    # Deduplicate targets only when extracted via fuzzy/implied expansion while preserving legacy intentional order.
    if opts["semantic"] and len(targets) > 1:
        targets = list(dict.fromkeys(targets))
    opts["targets"] = targets
    if len(targets) > 3 or set(targets) & set(opts["exclude"]):
        raise ValueError("请指定最多三个同时出现且不互相排除的目标")
    if opts["relation"]:
        text = re.sub("后面|后方|后边|跟着|跟随|前面|前方|前边|持续", "", text)
    text = re.sub(r"同时|以及|并且|和|与|且|还有", "", text)
    residual = re.sub(FILL, "", text).strip()
    if (len(targets) == 1 and not opts["relation"] and not opts["semantic"]
            and re.fullmatch("红色|黑色|蓝色|黄色|白色|绿色|橙色|灰色", residual)):
        opts["open"] = re.sub(FILL, "", description)
        targets[:] = [opts["open"]]
    elif residual:
        is_compact_noun = (
            not targets and not rule and not opts["exclude"] and not opts["semantic"] and not opts["front"]
            and 1 <= len(residual) <= 6
            and bool(re.fullmatch(r"[\w\u4e00-\u9fff]+", residual))
            and not SCENE_PREDICATES.search(residual)
            and not CLAUSE_PARTICLES.search(residual)
        )
        if is_compact_noun:
            opts["open"] = residual if not residual.isascii() else text.strip(" ,，")
            targets.append(opts["open"])
        else:
            if len(residual) > 60 or not re.search(r"[\w\u4e00-\u9fff]", residual):
                raise ValueError("请描述要查找的物体或场景")
            opts["semantic"] = True
            notes.append(residual)
    if notes:
        opts["semantic_hint"] = "、".join(dict.fromkeys(notes))
    if not targets and not opts["tags"] and not opts["semantic"]:
        raise ValueError("请提供明确的目标、环境或事件")
    if not targets and (rule or opts["front"] or opts["exclude"]) and not opts["semantic"]:
        raise ValueError("请提供明确的目标、环境或事件")
    if len(targets) > 1 and "count" in rule and not opts["semantic"]:
        raise ValueError("多个目标的数量范围不明确")
    if opts["relation"] and len(targets) != 2:
        raise ValueError("请明确前后两个目标")
    if opts["front"] and targets == ["truck"] and not rule and not opts["exclude"] and not opts["semantic"]:
        opts.update(preset="back_truck", targets=[], front=False)
    return opts


def review_question(query, branch):
    """Build a bounded (<500 chars) non-priming VLM verification prompt from parsed slots."""
    rule = branch["rule"]
    targets = branch["targets"]
    names = ", ".join(ENGLISH_NAMES.get(t, t) for t in targets) if targets else "the described scene elements"
    count = rule.get("count", 1)
    parts = ["Does this dashcam sequence clearly show the scene 「" + query[:80] + "」?"]
    if rule.get("cluster") and count >= 3:
        parts.append(
            "Check whether at least %d %s are gathered or concentrated together in the same local area "
            "(even if at medium distance along the street, crosswalk, roadside, or building front). "
            "An empty road or only one or two isolated individuals far apart does not qualify." % (count, names)
        )
    elif count >= 2 and targets:
        parts.append("Check whether at least %d distinct %s are visible simultaneously." % (count, names))
    elif targets:
        parts.append("Check whether %s matching 「%s」 is clearly visible." % (names, query[:60]))
    if rule.get("zone") == "side":
        parts.append("Targets should be positioned along the roadside, curb, shoulder, or sidewalk.")
    elif rule.get("corridor") or branch.get("front"):
        parts.append("Targets should be in or directly ahead of the ego driving lane.")
    if rule.get("crossing"):
        parts.append("Require a pedestrian on foot actively walking laterally across the vehicle roadway/lane (riders, vehicles, or people only standing/walking along the sidewalk edge do not qualify).")
    for pat, gloss in SEMANTIC_GLOSS:
        if re.search(pat, query) or re.search(pat, branch.get("semantic_hint", "")):
            parts.append("Specifically require: " + gloss + ".")
    if branch["tags"]:
        parts.append("Environment context: " + "、".join(branch["tags"].values()) + ".")
    if branch["exclude"]:
        parts.append("Exclude scenes containing: " + ", ".join(branch["exclude"]) + ".")
    return " ".join(parts)[:500]


def plan_scene(query):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 160 or not query.isprintable():
        raise ValueError("请输入 1 至 160 字的场景描述")
    q = unicodedata.normalize("NFKC", query).lower().strip(" 。?")
    q = re.sub(r"(?<=\d) +(?=[米帧秒])", "", q)
    parts = re.split("或者|或是|或|\\bor\\b", q)
    if len(parts) > 4 or any(not s.strip() for s in parts):
        raise ValueError("每次最多四组完整的备选条件")
    branches = [_branch(s.strip()) for s in parts]
    if len(parts) > 1 and len({str(b["tags"]) for b in branches}) > 1 and any(not b["tags"] for b in branches):
        raise ValueError("请为每个备选场景分别写明环境条件")
    semantic = any(b.get("semantic") for b in branches)
    static = not semantic and any(
        b["open"] or any(t not in TRACKED | {"speed_bump"} for t in b["targets"]) for b in branches
    )
    verify = semantic or any(b["relation"] or b["preset"] or b["front"] for b in branches)
    data = dict(version=VERSION, query=q, branches=branches, review_only=True,
                recommended="ground" if static else "vote" if verify else "evidence")
    if any(tsr_mining.LABEL in b["targets"] + b["exclude"] for b in branches):
        data.update(tsr_route=tsr_mining.contract(), recommended="ground")
    return dict(data, plan_id=digest(data))


def _kind(d):
    return d.get("raw_label") or d["label"]


def _is(d, target):
    if target == "rider":
        return _kind(d) in ("bicycle", "motorcycle", "electric scooter") and (
            d.get("rider_support") or _kind(d) == "electric scooter"
        )
    if target == "vehicle":
        return _kind(d) in ("car", "bus", "truck")
    return _kind(d) == target


def _common(clip, branch, stats):
    tags = clip["tags"]
    semantic = branch.get("semantic", False)
    for field, value in branch["tags"].items():
        present = tags.get(field)
        if not present:
            # Sparse unannotated context tags on stored clips should be verified visually by 7B VLM
            # in semantic mode, while time/weather and deterministic evidence queries remain strict.
            if semantic and field in ("junction", "scene", "road_shape", "road_surface", "events"):
                continue
            stats.add("missing_" + field)
            return False
        if value not in present:
            if semantic and field == "events" and present == ["无事件"]:
                continue
            contradictions = TAG_CONTRADICTIONS.get((field, value))
            if semantic and field in ("junction", "scene") and contradictions and not (set(present) & contradictions):
                continue
            return False
    for label in branch["exclude"]:
        if any(_is(d, label) for t in clip["tracks"] for d in t) or STATIC.get(label) in tags.get("static_obstacles", []):
            return False
    return True


def _relation(a, b):
    """a follows b in ego coordinates. Pixels are only a review proxy."""
    if all("x_m" in d and "y_m" in d for d in (a, b)):
        return "metric" if 0 < a["x_m"] < b["x_m"] and abs(a["y_m"] - b["y_m"]) <= 2 else None
    if all("range_m" in d for d in (a, b)) and a["range_m"] >= b["range_m"]:
        return None
    l, _, r, y = a["box"]
    u, _, v, z = b["box"]
    if abs((l + r - u - v) / 2) <= max(.08, (r - l + v - u) / 2) and y > z:
        return "image_proxy"


def _in_zone(d, branch):
    l, t, r, b = d["box"]
    cx = (l + r) / 2
    rule = branch["rule"]
    if branch["front"] and not .25 <= cx <= .75:
        return False
    if "corridor" in rule and not rule["corridor"][0] <= cx <= rule["corridor"][1]:
        return False
    if rule.get("zone") == "side" and not (cx <= .42 or cx >= .58):
        return False
    if rule.get("crossing") and not (.16 <= cx <= .84 and b >= .38):
        return False
    return True


def _metric_ok(d, rule):
    if "min_m" in rule and d.get("range_m", -1) < rule["min_m"]:
        return False
    if "max_m" in rule and d.get("range_m", float("inf")) > rule["max_m"]:
        return False
    if "ttc_s" in rule and d.get("longitudinal_ttc_s", float("inf")) >= rule["ttc_s"]:
        return False
    return True


def _cluster_group(items, count, want_cluster, has_3d=False):
    """Return the strongest spatially coherent subset of (tid, det) in a single frame."""
    if len(items) < count:
        return None
    if not want_cluster:
        ranked = sorted(items, key=lambda p: p[1].get("score", 0) * ((p[1]["box"][3] - p[1]["box"][1]) ** .5), reverse=True)
        return ranked
    best = None
    best_score = -1.0
    coords = []
    for tid, d in items:
        l, t, r, b = d["box"]
        coords.append((tid, d, (l + r) / 2, b, max(1e-3, b - t), max(1e-3, r - l)))
    min_scale = .28 if has_3d else .40
    max_dy = .28 if has_3d else .22
    for _, _, cx0, b0, h0, _ in coords:
        members = []
        for tid, d, cx, b, h, w in coords:
            max_h = max(h0, h)
            dx_lim = min(.46 if has_3d else .42, max(.22, 2.8 * max_h))
            dy_lim = min(max_dy, max(.10, 1.2 * max_h))
            if abs(cx - cx0) <= dx_lim and abs(b - b0) <= dy_lim and min(h0, h) >= min_scale * max_h:
                members.append((tid, d, cx, b, h * w * max(.2, d.get("score", .5))))
        if len(members) < count:
            continue
        members.sort(key=lambda m: abs(m[2] - cx0) + 1.5 * abs(m[3] - b0))
        core = members[:max(count, min(len(members), count + 2))]
        span_x = max(m[2] for m in core) - min(m[2] for m in core)
        span_y = max(m[3] for m in core) - min(m[3] for m in core)
        if span_x > (.48 if has_3d else .44) or span_y > (.30 if has_3d else .24):
            continue
        score = len(members) + sum(m[4] for m in members[:6]) - .5 * span_x - .8 * span_y
        if score > best_score:
            best_score = score
            best = [(m[0], m[1]) for m in members]
    return best


def roadside_context(clip):
    # Lane polynomial curvature is not a pixel coordinate. Only flag persistent
    # sidewalk-dominant scenes without any reliable pair of lane markings.
    obs = [o for o in clip.get("context", {}).get("road_observations", [])
           if isinstance(o, dict) and all(isinstance(o.get(k), (float,int)) for k in ("road","sidewalk"))]
    return len(obs) >= 3 and sum(not o.get("lane_pair") and o["road"] < .09
                                  and o["sidewalk"] > o["road"] for o in obs) >= .75*len(obs)


def _cutin_tracks(clip, observed, lidar_active):
    """Identify vehicles/riders laterally cutting into the ego lane corridor while approaching/close."""
    matched = set()
    for tid, track in enumerate(clip.get("tracks", ())):
        pts = [
            d for d in track
            if d["frame"] in observed and (_is(d, "vehicle") or _is(d, "rider") or _is(d, "motorcycle"))
            and d.get("score", 1.0) >= 0.36
        ]
        if len(pts) < 3:
            continue
        pts.sort(key=lambda d: d["frame"])
        cxs = [(d["box"][0] + d["box"][2]) / 2.0 for d in pts]
        bs = [d["box"][3] for d in pts]
        areas = [max(1e-5, (d["box"][2] - d["box"][0]) * (d["box"][3] - d["box"][1])) for d in pts]
        if max(bs) < 0.44:
            continue
        # Require lateral convergence toward ego lane center (x = 0.5) and non-receding apparent size
        inward = abs(cxs[0] - 0.5) - abs(cxs[-1] - 0.5)
        total_lat = max(cxs) - min(cxs)
        enters_center = abs(cxs[-1] - 0.5) <= 0.24 or min(abs(cx - 0.5) for cx in cxs[len(cxs) // 2:]) <= 0.20
        if inward >= 0.042 and total_lat >= 0.050 and enters_center and max(areas[len(areas) // 2:]) >= 0.82 * areas[0]:
            if lidar_active:
                with_3d = [d for d in pts if "x_m" in d and "y_m" in d]
                if len(with_3d) >= 2:
                    if min(d["x_m"] for d in with_3d) > 42.0:
                        continue
                    if abs(with_3d[0]["y_m"]) - abs(with_3d[-1]["y_m"]) < 0.35 and abs(with_3d[-1]["y_m"]) > 2.2:
                        continue
            matched.add(tid)
    return matched


def _dartout_tracks(clip, observed):
    """Identify VRUs suddenly emerging adjacent to an occluding vehicle with rapid lateral motion."""
    veh_by_frame = defaultdict(list)
    for tr in clip.get("tracks", ()):
        for d in tr:
            if d["frame"] in observed and _is(d, "vehicle") and d.get("score", 1.0) >= 0.40:
                veh_by_frame[d["frame"]].append(d)
    if not veh_by_frame:
        return set()
    matched = set()
    for tid, track in enumerate(clip.get("tracks", ())):
        pts = [
            d for d in track
            if d["frame"] in observed and (_is(d, "person") or _is(d, "rider") or _is(d, "bicycle")
                                           or _is(d, "motorcycle") or _is(d, "dog"))
            and d.get("score", 1.0) >= 0.35 and d["box"][3] >= 0.38
        ]
        if len(pts) < 3:
            continue
        pts.sort(key=lambda d: d["frame"])
        cxs = [(d["box"][0] + d["box"][2]) / 2.0 for d in pts]
        if max(cxs) - min(cxs) < 0.032:
            continue
        # Early sighting of VRU must sit immediately beside or slightly overlapping a larger vehicle
        early = pts[:min(3, len(pts))]
        near_occluder = False
        for d in early:
            l1, t1, r1, b1 = d["box"]
            a1 = max(1e-5, (r1 - l1) * (b1 - t1))
            for df in range(d["frame"] - 1, d["frame"] + 2):
                for vd in veh_by_frame.get(df, ()):
                    l2, t2, r2, b2 = vd["box"]
                    a2 = max(1e-5, (r2 - l2) * (b2 - t2))
                    gap_x = max(0.0, l1 - r2, l2 - r1)
                    if a2 >= 1.8 * a1 and gap_x <= 0.075 and abs(b2 - b1) <= 0.18:
                        near_occluder = True
                        break
                if near_occluder:
                    break
            if near_occluder:
                break
        if near_occluder:
            matched.add(tid)
    return matched


def _braking_tracks(clip, observed, lidar_active, hard_brake=False, require_lamp=False):
    """Identify central-corridor lead vehicles closing rapidly or illuminating rear brake/hazard lamps."""
    if lidar_active:
        scene_lidar.ensure_metric_tracks(clip, ["vehicle"], {"ttc_s": 5.5})
    matched = set()
    for tid, track in enumerate(clip.get("tracks", ())):
        pts = [
            d for d in track
            if d["frame"] in observed and (_is(d, "vehicle") or _is(d, "motorcycle"))
            and d.get("score", 1.0) >= 0.40
        ]
        if len(pts) < 3:
            continue
        pts.sort(key=lambda d: d["frame"])
        in_lane = [
            d for d in pts
            if 0.28 <= (d["box"][0] + d["box"][2]) / 2.0 <= 0.72
            and d["box"][3] >= 0.48
            and (d["box"][3] - d["box"][1]) >= 0.075
        ]
        if len(in_lane) < 2:
            continue
        # Measure rapid short-window closing loom (within <=6 frames), not slow 15s cruising approach
        short_loom = 1.0
        for a_idx, d0 in enumerate(pts):
            a0 = max(1e-5, (d0["box"][2] - d0["box"][0]) * (d0["box"][3] - d0["box"][1]))
            for d1 in pts[a_idx + 1:]:
                if d1["frame"] - d0["frame"] > 6:
                    break
                a1 = max(1e-5, (d1["box"][2] - d1["box"][0]) * (d1["box"][3] - d1["box"][1]))
                short_loom = max(short_loom, a1 / a0)
        lidar_closing = any(
            d.get("longitudinal_ttc_s", 99.0) <= 5.0 or d.get("relative_vx", 0.0) <= -1.8
            for d in pts
        )
        sample_dets = [in_lane[0], in_lane[len(in_lane) // 2], in_lane[-1]]
        max_lamp = max(scene_ego_flow.brake_lamp_score(clip, d["frame"], d["box"]) for d in sample_dets)
        has_readable_img = any(
            clip["frames"][d["frame"]].get("path") and os.path.isfile(str(clip["frames"][d["frame"]].get("path", "")))
            for d in sample_dets if d["frame"] < len(clip.get("frames", ()))
        )
        if require_lamp and has_readable_img and max_lamp < 0.024:
            continue
        if hard_brake and not (short_loom >= 1.32 or lidar_closing or max_lamp >= 0.032):
            continue
        if require_lamp and not hard_brake and has_readable_img and max_lamp < 0.024:
            continue
        matched.add(tid)
    return matched


def _semantic_group_events(clip, branch, query, observed):
    """Fast O(F * M^2) multi-object / spatial-cluster / behavioral Stage-1 matcher with 3D LiDAR fusion."""
    rule = branch["rule"]
    targets = branch["targets"]
    count = rule.get("count", 1)
    min_frames = rule.get("frames", 3)
    want_cluster = bool(rule.get("cluster"))
    want_crossing = bool(rule.get("crossing"))
    want_congestion = bool(rule.get("congestion"))
    q_hint = query + " " + branch.get("semantic_hint", "")
    want_cutin = bool(re.search(r"变道|加塞|切入|并线|强行并入|抢道", q_hint))
    want_dartout = bool(re.search(r"鬼探头|窜出|冲出|车缝穿出|车后冲出", q_hint))
    want_hard_brake = bool(re.search(r"急刹|急停|急减速|追尾", q_hint))
    want_lamp = bool(re.search(r"刹车灯|双闪", q_hint))
    lidar_active = scene_lidar.has_lidar(clip)
    if not lidar_active and (want_congestion or want_crossing) and roadside_context(clip):
        return []
    if want_congestion and lidar_active:
        speeds = scene_lidar.ego_speeds(clip)
        if speeds and min(speeds) > 4.8:
            return []
    interaction_tracks = None
    if want_cutin:
        interaction_tracks = _cutin_tracks(clip, observed, lidar_active)
        if not interaction_tracks:
            return []
    if want_dartout:
        dt_set = _dartout_tracks(clip, observed)
        interaction_tracks = dt_set if interaction_tracks is None else (interaction_tracks & dt_set)
        if not interaction_tracks:
            return []
    if want_hard_brake or want_lamp:
        br_set = _braking_tracks(clip, observed, lidar_active, hard_brake=want_hard_brake, require_lamp=want_lamp)
        interaction_tracks = br_set if interaction_tracks is None else (interaction_tracks & br_set)
        if not interaction_tracks:
            return []
    crossing_tracks = set()
    if want_crossing:
        min_dx = .025 if lidar_active else .045
        for tid, track in enumerate(clip["tracks"]):
            cxs = [(d["box"][0] + d["box"][2]) / 2 for d in track
                   if d["frame"] in observed and _is(d, "person") and d.get("score", 1.) >= .38
                   and not d.get("rider_support") and d["box"][3] >= .40]
            if len(cxs) >= 3 and max(cxs) - min(cxs) >= min_dx:
                crossing_tracks.add(tid)
        if not crossing_tracks:
            return []
    by_frame = defaultdict(dict)
    for tid, track in enumerate(clip["tracks"]):
        if want_crossing and tid not in crossing_tracks:
            continue
        if interaction_tracks is not None and tid not in interaction_tracks:
            continue
        for d in track:
            i = d["frame"]
            if i not in observed or d.get("score", 1.) < .35:
                continue
            if not any(_is(d, t) for t in targets):
                continue
            if not _in_zone(d, branch) or not _metric_ok(d, rule):
                continue
            by_frame[i][tid] = d
    matched_frames = []
    frame_groups = {}
    for i in sorted(by_frame):
        items = list(by_frame[i].items())
        if len(targets) > 1 and count <= 1:
            if not all(any(_is(d, t) for _, d in items) for t in targets):
                continue
            group = items
        else:
            # Keep the same visual group and review frames with or without depth.
            group = _cluster_group(items, count, want_cluster)
        if group:
            matched_frames.append(dict(frame=i))
            frame_groups[i] = group
    if not matched_frames:
        return []
    base_question = review_question(query, branch)
    stationary_side = rule.get("zone") == "side" and bool(
        re.search(r"停着|停放|违停|临停", query + branch.get("semantic_hint", ""))
    )
    result = []
    for run in mining._runs(matched_frames, max_gap=1):
        frames = [x["frame"] for x in run]
        if len(frames) < min_frames:
            continue
        if "min_seconds" in rule:
            ts = clip.get("times")
            if not ts or ts[frames[-1]] - ts[frames[0]] < rule["min_seconds"] or any(
                ts[b] - ts[a] > 1 for a, b in zip(frames, frames[1:])
            ):
                continue
        lidar_notes = []
        if lidar_active:
            if want_cluster:
                ok, note = scene_lidar.verify_crowd_3d(clip, frame_groups, frames, count)
                if not ok:
                    continue
                if note:
                    lidar_notes.append(note)
            if want_crossing:
                run_tids = sorted({tid for i in frames for tid, _ in frame_groups[i]} & crossing_tracks)
                ok, note = scene_lidar.verify_crossing_3d(clip, run_tids, frames)
                if not ok:
                    continue
                if note:
                    lidar_notes.append(note)
            if want_congestion:
                ok, note = scene_lidar.verify_congestion_3d(clip, frame_groups, frames, count)
                if not ok:
                    continue
                if note:
                    lidar_notes.append(note)
            if rule.get("zone") == "side":
                ok, note = scene_lidar.verify_roadside_3d(clip, frame_groups, frames, stationary=stationary_side)
                if not ok:
                    continue
                if note:
                    lidar_notes.append(note)
        else:
            if want_crossing:
                run_tids = sorted({tid for i in frames for tid, _ in frame_groups[i]} & crossing_tracks)
                if not scene_ego_flow.verify_camera_crossing(clip, run_tids, frames):
                    continue
            if want_congestion:
                if not scene_ego_flow.verify_camera_congestion(clip, frame_groups, frames):
                    continue
        freq = defaultdict(int)
        for i in frames:
            for tid, _ in frame_groups[i]:
                freq[tid] += 1
        primary = [tid for tid, _ in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:max(count, len(targets))]]
        e = mining._event(clip, "custom", frames, primary, "7B多帧复核目标数量、位置与场景语义", 3, 3)
        peak = max(frames, key=lambda i: (len(frame_groups[i]), sum(d.get("score", 0) for _, d in frame_groups[i][:6])))
        marks = {}
        for i in range(e["start"], e["end"] + 1):
            if i in frame_groups:
                top = sorted(frame_groups[i], key=lambda p: p[1].get("score", 0), reverse=True)[:6]
                marks[i] = [dict(track=tid, box=d["box"], score=d.get("score", 0)) for tid, d in top]
        routes = ["cluster_tracks"] if want_cluster else ["semantic_tracks"]
        question = base_question
        if lidar_notes:
            routes.append("lidar_3d")
            # Do not inject occluded laser point-cluster counts on crowds, which undercount visually visible people.
            if not want_cluster:
                question = (base_question + " " + " ".join(lidar_notes))[:500]
        e.update(
            keyframe=peak,
            key_sha=clip["frames"][peak].get("source_sha256"),
            marks=marks,
            routes=routes,
            semantic=True,
            review_question=question,
            **({"lidar_telemetry": " ".join(lidar_notes)} if lidar_notes else {}),
        )
        result.append(e)
        if len(result) >= 16:
            break
    return result


def _match(clip, b, stats, query=""):
    if not _common(clip, b, stats):
        return []
    if b["preset"]:
        return mining.mine_events(clip, dict(code=b["preset"]))
    rule = b["rule"]
    targets = b["targets"]
    semantic = b.get("semantic", False)
    observed = [i for i, f in enumerate(clip["frames"]) if f.get("readable") and f.get("source_sha256")]
    if not observed:
        stats.add("missing_frames")
        return []
    if not targets:
        if semantic:
            if len(observed) < 3:
                return []
            e = mining._event(clip, "semantic_probe", observed, [], "7B多帧复核开放场景语义", 0, 0)
            e.update(routes=["semantic_probe"], semantic=True, review_question=review_question(query, b))
            return [e]
        return [mining._event(clip, "environment", observed, [], "复核环境标签及其出现区间", 0, 0)]
    if "min_seconds" in rule and not clip.get("times"):
        stats.add("missing_time")
        return []
    if any(k in rule for k in ("min_m", "max_m", "ttc_s")):
        field = "longitudinal_ttc_s" if "ttc_s" in rule else "range_m"
        if not any(field in d and _is(d, targets[0]) for t in clip["tracks"] for d in t):
            scene_lidar.ensure_metric_tracks(clip, targets, rule)
        if not any(field in d and _is(d, targets[0]) for t in clip["tracks"] for d in t):
            stats.add("missing_metric")
            return []
    # Use the fast O(F * M^2) matcher for semantic queries, crowds (count >= 3), clustering, or spatial zones.
    if (semantic and not b["relation"]) or rule.get("cluster") or rule.get("zone") or rule.get("crossing") or rule.get("count", 1) >= 3:
        observed_set = set(observed)
        events = _semantic_group_events(clip, b, query, observed_set)
        if not events and len(targets) == 1 and not rule and STATIC.get(targets[0], targets[0]) in clip["tags"].get("static_obstacles", []):
            if len(observed) >= 3:
                e = mining._event(clip, "semantic_probe" if semantic else "static_tag", observed, [],
                                  "仅有片段标签，需多帧核对场景语义", 0, 0)
                if semantic:
                    e.update(routes=["static_tag", "semantic_probe"], semantic=True,
                             review_question=review_question(query, b))
                events = [e]
        return events
    if len(targets) == 1 and not b["front"] and targets[0] not in ("vehicle", "rider") and "count" not in rule:
        name = targets[0]
        spec = dict(classes=[name], frames=1 if name not in TRACKED else 3, max_gap=1)
        spec.update(rule)
        if name == "speed_bump":
            spec["code"] = "speed_bump"
            spec["max_gap"] = 0
        events = mining.mine_events(clip, spec)
        if not events and not rule and STATIC.get(name, name) in clip["tags"].get("static_obstacles", []):
            events = [mining._event(clip, "static_tag", observed, [], "仅有片段标签，需核对位置", 0, 0)]
        return events
    # Join by frame AND track identity. Do not stitch a succession of distinct objects.
    groups = []
    for name in targets:
        group = {}
        for tid, track in enumerate(clip["tracks"]):
            dets = {d["frame"]: d for d in track if _is(d, name) and
                    (not b["front"] or .25 <= (d["box"][0] + d["box"][2]) / 2 <= .75)}
            if dets:
                group[tid] = dets
        groups.append(group)
    count = rule.get("count", 1)
    if count > 1:
        groups *= count
    if any(not group for group in groups):
        return []
    if count > 1:
        pairs = combinations(groups[0], count)
    else:
        pairs = product(*groups)
    result = []
    question = review_question(query, b) if semantic else ""
    for n, ids in enumerate(pairs):
        if n >= 4096:
            stats.add("combination_limit")
            break
        if len(set(ids)) != len(ids):
            continue
        tracks = [g[k] for g, k in zip(groups, ids)]
        common = sorted(set(observed).intersection(*tracks))
        seq = []
        for i in common:
            rows = [t[i] for t in tracks]
            if any(not _metric_ok(d, rule) for d in rows):
                continue
            evidence = "center_proxy" if b["front"] else "tracks"
            if b["relation"]:
                evidence = _relation(*(rows if b["relation"] == "first_behind" else rows[::-1]))
                if not evidence:
                    continue
            seq.append(dict(frame=i, evidence=evidence))
        for run in mining._runs(seq):
            frames = [x["frame"] for x in run]
            if len(frames) < rule.get("frames", 3):
                continue
            if "min_seconds" in rule:
                ts = clip["times"]
                if ts[frames[-1]] - ts[frames[0]] < rule["min_seconds"] or any(ts[i] - ts[i - 1] > 1 for i in frames[1:]):
                    continue
            sources = sorted({x["evidence"] for x in run})
            e = mining._event(clip, "custom", frames, list(ids), "复核目标身份、相对位置和运动", 3, 3)
            extra = dict(routes=sources)
            if semantic:
                extra.update(semantic=True, review_question=question)
            result.append(dict(e, **extra))
            if len(result) >= 64:
                stats.add("candidate_limit")
                return result
    return result


def language_events(clip, plan, stats=None):
    stats = set() if stats is None else stats
    events = []
    query = plan.get("query", "")
    for i, b in enumerate(plan["branches"]):
        for event in _match(clip, b, stats, query):
            event.update(query=plan["plan_id"], branch=i)
            events.append(event)
    return events
