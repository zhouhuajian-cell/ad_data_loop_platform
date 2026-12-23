"""Find additional training examples without assuming a 'diverge' node is labelled.
Never use these proposals as test labels. Coordinates are metres in survey XY.
"""

from pathlib import Path
import json
import numpy as np
from scipy.spatial import cKDTree
from lane_geo_training import Camera, records, read
from audit_lane_fork_geometry import branch_geometry


def start_points(parts, forward):
    # A feature may be stored backwards. Determine order using vehicle motion.
    ordered = sorted(parts, key=lambda v: np.median(v[:, :2] @ forward))
    if len(ordered) < 2:
        return
    for i in range(len(ordered) - 1):
        a = ordered[i]
        x = a[:, :2] @ forward
        if i and x.min() - (ordered[i - 1][:, :2] @ forward).max() < 12:
            continue
        yield np.median(a[x <= x.min() + 0.22], axis=0), ordered[i:]


def mine(root):
    cam = Camera(root, allow_dated_lidar=True)
    paths = cam.pose[:, 1:4]
    route = cKDTree(paths)
    curves = records(root)
    solids = [
        (k, n, v)
        for k, n, v in curves
        if n in ("白色实线15", "白色实线40", "黄色实线15")
    ]
    if not solids:
        return
    nodes = [
        f["geometry"]["coordinates"]
        for f in read(root, "分岔点和汇入点")
        if f["geometry"]["type"] == "Point"
        and f["properties"]["pt_type"].strip() == "diverge"
    ]
    points = np.concatenate([v for _, _, v in solids])
    ids = np.concatenate([np.full(len(v), i) for i, (_, _, v) in enumerate(solids)])
    tree = cKDTree(points)
    dashes = {}
    for k, n, v in curves:
        if n.startswith(("白色虚线", "黄色虚线")) and n[4:].isdigit():
            dashes.setdefault(k, []).append(v)
    for key, parts in dashes.items():
        if len(parts) < 2:
            continue
        _, idx = route.query(parts[0][0])
        forward = paths[min(idx + 5, len(paths) - 1), :2] - paths[max(idx - 5, 0), :2]
        if np.linalg.norm(forward) < 0.5:
            continue
        forward /= np.linalg.norm(forward)
        for q, islands in start_points(parts, forward):
            dist, i = route.query(q)
            if dist > 12:
                continue
            f = paths[min(i + 5, len(paths) - 1), :2] - paths[max(i - 5, 0), :2]
            if np.linalg.norm(f) < 0.5:
                continue
            f /= np.linalg.norm(f)
            if f @ forward < 0.8:
                continue
            # Search behind the first visible paint for an unpainted initial gap.
            probes = q - np.outer(np.arange(11), np.r_[f, 0])
            nearest, indices = tree.query(probes)
            checked = set()
            for d, index in zip(nearest, indices):
                if d > 0.8 or ids[index] in checked:
                    continue
                checked.add(ids[index])
                k, n, solid = solids[ids[index]]
                origin = points[index]
                result = branch_geometry(origin, f, solid, islands)
                if result is None:
                    continue
                contact = origin + np.r_[f, 0] * result["contact_m"]
                near = min((np.linalg.norm(contact - a) for a in nodes), default=None)
                yield dict(
                    pack=str(root),
                    main=k,
                    branch=key,
                    contact=contact.tolist(),
                    node_distance=near,
                    **result
                )


if __name__ == "__main__":
    import sys

    roots = sorted(
        {
            Path(json.loads(s)).parent.parent
            for s in open(sys.argv[1])
            if "bev_gnd_Bytetree/" in s
        }
    )
    with open(sys.argv[2], "x") as log:
        for p in roots:
            for row in mine(p):
                print(json.dumps(row), file=log, flush=True)
