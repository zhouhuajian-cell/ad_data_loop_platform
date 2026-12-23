"""Mine review candidates from aligned Clip tracks. No publication of labels."""
from collections import defaultdict
from itertools import combinations

VERSION = "traffic-candidates-1"
TITLES = {
    "pr_ahead_car": "前方多行人",
    "rd_ahead_car": "前方多骑行者",
    "pr_between_nearby_car": "车间行人横移",
    "motorcycle_back_veh": "夜间摩托车与前车",
    "back_truck": "前方货车",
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
