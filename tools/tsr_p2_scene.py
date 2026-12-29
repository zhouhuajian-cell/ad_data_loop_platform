"""Conservative RO street appearance and sign compatibility. Never produces training truth."""
import hashlib
import json
import math
import re

if __package__:
    from .tsr_p2_coverage import assess
else:
    from tsr_p2_coverage import assess

POLICY = "ro-context-v1"
STREETS = ("built_up", "divided_fast", "open_road")
CROSSINGS = {"ro_road_sign_g01", "ro_road_sign_g02"}
TURN = {"prohibition_no_left", "prohibition_no_right", "prohibition_no_u_turn",
        "mandatory_go_straight", "ro_road_sign_g04", "ro_road_sign_g83", "prohibition_no_entry"}
# Alternatives are limited to the same family and location. These are proposal bands, not a
# determination of road class or of what speed a particular driver can legally travel at.
PROPOSALS = {"built_up": (30, 50), "open_road": (50, 60, 70, 80, 90),
             "divided_fast": (70, 80, 90, 100)}
SPEED = re.compile(r"speed_limit_([1-9][0-9]{0,2})")


def overlap(a, b):
    return max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))


def iou(a, b):
    intersection = overlap(a, b)
    return intersection / (overlap(a, a) + overlap(b, b) - intersection)


def stable(answers):
    """Two orderings of the same question count as a single, optional vote."""
    if len(answers) != 2 or set(answers[0]) != set(answers[1]):
        raise ValueError("incomplete counterbalanced votes")
    votes = []
    for vote in answers:
        if (not all(type(v) in (int, float) and 0 <= v <= 1 for v in vote.values())
                or abs(sum(vote.values()) - 1) > 1e-4):
            raise ValueError("invalid judge scores")
        label = max(vote, key=vote.get)
        votes.append(label if vote[label] >= .65 else "unclear")
    return votes[0] if votes[0] == votes[1] else "unclear"


def ranked(scores):
    """Compare just the three scenery classes. Junction and work zone are separate cues."""
    if not all(type(v) in (float, int) and math.isfinite(v) and -1 <= v <= 1 for v in scores.values()):
        raise ValueError("invalid cosine")
    a, b, _ = sorted(STREETS, key=scores.get, reverse=True)
    return a, round(scores[a]-scores[b], 7)


def scene(e):
    m = e["mapillary"]
    if not all(type(v) in (int, float) and 0 <= v <= 1 for v in m.values()):
        raise ValueError("invalid area")
    votes = [ranked(e[k]) for k in ("siglip", "clip")]
    first, second = (v[0] for v in votes)
    vlm = stable(e["judge"]["street"])
    paired = first == second and min(v[1] for v in votes) >= .004
    support = {first, second}
    zebra = m["crosswalk"] + m["zebra"] >= .0006
    signal = m["traffic_light"] >= .00015
    foot = m["sidewalk"] + m["pedestrian_area"]
    guard = m["barrier"] + m["guard_rail"]
    town = (m["building"] >= .025 and (foot >= .004 or signal or zebra))
    fast = (guard >= .008 and m["building"] < .025 and foot < .004 and not zebra and not signal)
    rural = (m["vegetation"] >= .09 and m["building"] < .025 and foot < .006 and not signal)
    visible = m["road"] >= .06 and m["tunnel"] < .10
    gates = {"built_up": town, "divided_fast": fast, "open_road": rural}
    label, basis = "unclear", "insufficient"
    if visible:
        if paired and gates[first] and (vlm not in STREETS or vlm == first):
            label, basis = first, "dual_pixels"
        elif vlm in support and gates[vlm] and not paired:
            label, basis = vlm, "judge_pixels"
        elif paired and vlm == first and first == "open_road" and not (town or fast):
            label, basis = first, "dual_judge"
        elif (paired and vlm in STREETS and vlm != first) or first != second:
            basis = "conflicting"
    def secondary(k):
        return all(e[model][k] >= max(e[model][s] for s in STREETS)
                   for model in ("siglip", "clip"))
    return dict(label=label, basis=basis, votes=votes, judge=vlm, crossing=zebra, signal=signal,
                work_zone=secondary("work_zone"), junction=signal or secondary("junction"),
                access=secondary("access") and m["parking"] >= .002, visible=visible)


def hints(record, detections):
    """Keep nonoverlapping whole-frame proposals separate from the delivered labels."""
    frame = record["frame"]
    extra, weak, matched = [], [], []
    obj, = record["objects"]
    for det in detections:
        box, score = det["box"], det["score"]
        if (type(score) not in (float, int) or not .35 <= score <= 1
                or len(box) != 4 or not all(type(x) is int for x in box)
                or not (0 <= box[0] < box[2] <= frame["width"] and 0 <= box[1] < box[3] <= frame["height"])):
            raise ValueError("invalid detection")
        if iou(box, obj["source_bbox"]) >= .50 and score >= .60:
            matched.append(det["family"])
        if max(iou(box, t["box"]) for t in frame["targets"]) < .15:
            key = json.dumps([frame["frame_id"], box], separators=(",", ":")).encode()
            item = dict(box=box, target_id="supplement_" + hashlib.sha256(key).hexdigest(),
                        score=score, family=det["family"])
            (extra if score >= .60 else weak).append(item)
    return dict(extra=extra, weak=weak, family=matched[0] if len(matched) == 1 else "unknown")


def _compatibility(symbol, road, source, sign):
    """An appearance conflict stops reuse, whereas lack of context requests evidence."""
    label = road["label"]
    town, fast, rural = (label == s for s in STREETS)
    limit = SPEED.fullmatch(symbol)
    if source == "crosswalk" and road["crossing"] and symbol not in CROSSINGS:
        return "hold", "lost_crossing"
    if limit:
        n = int(limit[1])
        if n > 130:
            return "hold", "above_ro_band"
        if n > 80 and town:
            return "hold", "high_in_town"
        if n > 100 and rural:
            return "hold", "high_on_open_road"
        if n <= 35 and fast and not road["work_zone"] and not road["access"]:
            return "hold", "low_on_divided"
        if label == "unclear":
            return "review", "uncertain_road"
        if road["work_zone"] or road["access"]:
            return "review", "special_zone"
        if n not in PROPOSALS[label]:
            return "review", "speed_needs_context"
        if source not in ("unknown", "speed_limit") and sign != "speed_limit":
            return "review", "source_family"
        if source != "speed_limit" and sign != "speed_limit":
            return "review", "source_unconfirmed"
        return "supported", "speed_context"
    if symbol in CROSSINGS:
        if fast and not road["crossing"]:
            return "hold", "crossing_on_divided"
        if road["crossing"] and label != "unclear" and not fast:
            return "supported", "visible_crossing"
        return "review", "check_crossing"
    if symbol == "ro_road_sign_g09":
        return "review", "check_hospital"
    if symbol == "ro_road_sign_g67":
        return "review", "check_information"
    if symbol == "ro_road_sign_f26":
        return "review", "check_lanes"
    if symbol == "ro_road_sign_g66":
        return "review", "check_advisory"
    if symbol == "warning_roadwork":
        if road["work_zone"] and road["visible"]:
            return "supported", "visible_work_zone"
        return "review", "check_work_zone"
    if symbol == "warning_crossroad":
        if road["junction"] and not fast and road["visible"]:
            return "supported", "visible_junction"
        return "review", "check_junction"
    if symbol in TURN:
        return "review", "check_direction"
    if symbol in ("warning_steep", "warning_steep_v2"):
        return "review", "check_slope"
    if symbol == "warning_slippery":
        return "review", "check_slippery"
    return "review", "check_restriction"


def classify(symbol, road, source, sign):
    status, reason = _compatibility(symbol, road, source, sign)
    if status != "hold" and sign == "non_sign":
        return "review", "source_uncertain"
    return status, reason


def classify_record(record, evidence):
    frame = record["frame"]
    if frame["country"] != "RO":
        raise ValueError("RO only")
    obj, = record["objects"]
    road = scene(evidence)
    other = hints(record, evidence["independent"])
    sign = stable(evidence["judge"]["sign"])
    status, reason = classify(obj["class"], road, other["family"], sign)
    unedited = {t["target_id"] for t in frame["targets"]} - {obj["target_id"]}
    diffs = evidence["delta"]
    if len(diffs) != len(unedited) or {r["target_id"] for r in diffs} != unedited:
        raise ValueError("missing neighbor evidence")
    deltas = dict(affected=sum(r["pixels"] > 0 for r in diffs), core=sum(r["core_pixels"] for r in diffs),
                  max_pixels=max((r["pixels"] for r in diffs), default=0))
    coverage = assess(record)
    if deltas["core"]:
        status, reason = "hold", "changed_neighbor"
    return dict(scene=road, sign=sign, hints=other, status=status, reason=reason, delta=deltas,
                coverage=coverage, training_eligible=False)
