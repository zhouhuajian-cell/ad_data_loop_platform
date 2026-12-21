"""Weak evidence uses observed geometry/motion and remains in the review facet."""
from collections import defaultdict


def trajectory_candidates(risks):
    result = defaultdict(list)
    for risk in risks:
        kind = risk.get("type")
        group = risk.get("group")
        if kind == "lateral" and abs(risk.get("change",0))>=1.8:
            label = "车辆变道"
        elif kind == "partial_relative_pass" and risk.get("relative_range",0)>=8:
            label = "车辆超车"
        elif kind == "vru_motion" and abs(risk.get("change",0))>=1.0:
            label = "行人横穿" if group == "Pedestrian" else "非机动车横穿"
        else:
            continue
        result[label].append(dict(risk, reason="实际轨迹存在相关运动，完整事件条件尚未确认"))
    return dict(result)


def camera_candidates(risks):
    result = defaultdict(list)
    for risk in risks:
        if risk.get("reason") == "visible_near_vru_lateral_motion" and len(risk.get("frames",[]))>=10:
            label = "行人横穿" if risk.get("label") == "行人" else "非机动车横穿"
        else:
            continue
        result[label].append(risk)
    return dict(result)


def record(context, candidates):
    weak = context.setdefault("weak_evidence", {})
    for dim, labels in candidates.items():
        for label, proof in labels.items():
            if not proof:
                continue
            weak.setdefault(dim, {})[label] = proof
            values = context.setdefault("candidate", {}).setdefault(dim, [])
            if label not in values:
                values.append(label)


def accepted(context, verified, manual=()):
    result = {}
    negatives = {"events":"无事件","junction":"无路口","traffic_sign":"无交通标志","static_obstacles":"无障碍物"}
    for dim, labels in context.get("weak_evidence", {}).items():
        if dim in manual:
            continue
        confirmed = set(verified.get(dim, []))
        if negatives.get(dim) in confirmed:
            continue
        ignored = confirmed | set(context.get("resolved_conflicts", {}).get(dim, {}))
        result[dim] = sorted(label for label, proof in labels.items()
                             if proof and label not in ignored and (label != negatives.get(dim) or
                                 dim=="junction" and label=="无路口" and any(p.get("negative_observed") for p in proof)))
    return {dim: labels for dim, labels in result.items() if labels}
