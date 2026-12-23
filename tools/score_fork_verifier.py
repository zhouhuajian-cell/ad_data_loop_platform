"""After sealing, check candidate direction and containment of a survey junction.
This is a diagnostic only: survey selection cannot certify exhaustive ground truth.
"""

import hashlib
import json
from itertools import groupby
from pathlib import Path

import numpy as np
from audit_lane_fork_geometry import audit
from lane_geo_training import Camera


def read_sealed(filename):
    path = Path(filename)
    seal = json.loads(Path(filename + ".sealed").read_text())
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != seal["digest"]:
        raise ValueError("modified predictions")
    data = list(map(json.loads, raw.splitlines()))
    if len(data) != seal["frames"] or len({r[1] for r in data}) != len(data):
        raise ValueError("incomplete or duplicated predictions")
    return data


def assign(hits, truth):
    from scipy.optimize import linear_sum_assignment

    cost = np.ones((len(hits), len(truth))) * 100
    for i, h in enumerate(hits):
        x, y, r, b = h["box"]
        for j, (side, (u, v), _) in enumerate(truth):
            if side == h["direction"] and x <= u <= r and y <= v <= b:
                cost[i, j] = np.hypot(
                    (u - (x + r) / 2) / max(1, r - x), (v - (y + b) / 2) / max(1, b - y)
                )
    rows, cols = linear_sum_assignment(cost)
    return [(int(i), int(j)) for i, j in zip(rows, cols) if cost[i, j] < 1]


def node_targets(events):
    """Count one point for one outgoing dashed feature; preserve unresolved parents."""
    by_point = {}
    parents = {}
    for event in events:
        key = tuple(event["point"])
        identity = (event["side"], event["branch_id"])
        if key in by_point and by_point[key] != identity:
            raise ValueError("conflicting outgoing branches require manual review")
        by_point[key] = identity
        parents.setdefault(key, set()).add(event["main_id"])
    return by_point, [
        dict(point=k, main_ids=sorted(v)) for k, v in parents.items() if len(v) > 1
    ]


def assign_points(pred, truth, radius=30):
    from scipy.optimize import linear_sum_assignment

    cost = np.full((len(pred), len(truth)), 1e6)
    for i, (side, x, y, _) in enumerate(pred):
        for j, (expected, (u, v), _) in enumerate(truth):
            dist = np.hypot(x - u, y - v)
            if side == expected and dist <= radius:
                cost[i, j] = dist
    a, b = linear_sum_assignment(cost)
    return [(int(i), int(j)) for i, j in zip(a, b) if cost[i, j] <= radius]


def score(filename):
    data = read_sealed(filename)
    direct = (
        json.loads(Path(filename + ".sealed").read_text()).get("variant") == "direct"
    )
    for p, group in groupby(data, key=lambda r: Path(r[0]).parent.parent):
        group = list(group)
        if not (p / "geojson" / "分岔点和汇入点.geojson").is_file():
            print(
                json.dumps(
                    dict(pack=p.name, excluded=len(group), reason="missing node layer")
                )
            )
            continue
        if len(list((p / "pose_opt").glob("*.txt"))) != 1:
            print(
                json.dumps(
                    dict(
                        pack=p.name,
                        excluded=len(group),
                        reason="missing or ambiguous optimized poses",
                    )
                )
            )
            continue
        camera = Camera.for_scoring(p)
        poses = {"%.3f" % r[0]: r for r in camera.pose}
        events, unresolved = node_targets(audit(p, camera))
        totals = np.zeros((2 if direct else 4, 3), int)
        seen = set()
        matched = [set() for _ in totals]
        valid = excluded = 0
        for path, _, size, hits in group:
            pose = poses.get(Path(path).stem)
            if pose is None or size != [camera.w, camera.h]:
                excluded += 1
                continue
            valid += 1
            truth = []
            for key, (side, _) in events.items():
                ix, uv = camera.project(np.array([key]), pose)
                if len(ix):
                    seen.add(key)
                    truth.append((side, uv[0], key))
            for i in range(len(totals)):
                if direct:
                    candidates = hits[i]
                    pairs = assign_points(candidates, truth)
                else:
                    candidates = [h for h in hits if not i or h["margins"][i - 1] >= 0]
                    pairs = assign(candidates, truth)
                matched[i].update(truth[j][2] for _, j in pairs)
                totals[i] += [
                    len(pairs),
                    len(candidates) - len(pairs),
                    len(truth) - len(pairs),
                ]
        print(
            json.dumps(
                dict(
                    pack=p.name,
                    valid=valid,
                    criterion="point_30px" if direct else "box_contains_point",
                    excluded=excluded,
                    survey=len(events),
                    unresolved_parents=unresolved,
                    visible=len(seen),
                    matched_events=list(map(len, matched)),
                    counts=totals.tolist(),
                )
            )
        )


def score_directory(directory):
    directory = Path(directory)
    manifest = json.loads((directory / "complete.json").read_text())
    files = []
    signatures = None
    seen = set()
    for i, folder in enumerate(manifest["packages"]):
        name = str(directory / f"{i:03}.jsonl")
        meta = json.loads(Path(name + ".sealed").read_text())
        common = {p: v for p, v in meta["files"].items() if not p.endswith(".json")}
        if not common or (signatures is not None and signatures != common):
            raise ValueError("model or training manifest changed between packages")
        signatures = common
        if meta["stride"] != manifest["stride"]:
            raise ValueError("changed stride")
        for path, digest, _, _ in read_sealed(name):
            if Path(path).parent != Path(folder) / "img_ori" or digest in seen:
                raise ValueError("unexpected or duplicated validation frame")
            seen.add(digest)
        files.append(name)
    if not seen:
        raise ValueError("no images")
    for name in files:
        score(name)


if __name__ == "__main__":
    import sys

    if Path(sys.argv[1]).is_dir():
        score_directory(sys.argv[1])
    else:
        score(sys.argv[1])
