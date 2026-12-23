"""Training-side survey audit only. Return hypotheses, never automatic truth."""

import numpy as np


def branch_geometry(origin, forward, solid, islands):
    """Use metric XY in travel coordinates. Inputs may be closed paint contours."""
    f = np.asarray(forward, float)[:2]
    if np.linalg.norm(f) < 1e-6:
        return None
    f = f / np.linalg.norm(f)
    axes = np.array([f, [-f[1], f[0]]]).T

    def local(pts):
        return (np.asarray(pts)[:, :2] - np.asarray(origin)[:2]) @ axes

    parent = local(solid)
    if parent[:, 0].min() > -2 or np.min(np.linalg.norm(parent, axis=1)) > 0.8:
        return None
    # Median across both sides of the painted contour at regular stations.
    stations = np.arange(-2, 31, 0.5)
    samples = []
    for s in stations:
        vals = parent[abs(parent[:, 0] - s) <= 0.3, 1]
        if not len(vals):
            break
        samples.append(np.median(vals))
    stations = stations[: len(samples)]
    if len(stations) < 13:
        return None
    runs = sorted((local(part) for part in islands), key=lambda a: a[:, 0].min())
    runs = [r for r in runs if r[:, 0].max() > 0]
    if len(runs) < 2:
        return None
    a, b = runs[:2]
    if (
        a[:, 0].min() < -0.8
        or a[:, 0].min() > 10
        or b[:, 0].min() - a[:, 0].max() < 0.35
    ):
        return None
    if b[:, 0].max() > stations[-1]:
        return None
    points = []
    for run in (a, b):
        if np.ptp(run[:, 0]) < 0.5:
            return None
        for segment in (
            run[run[:, 0] <= run[:, 0].mean()],
            run[run[:, 0] > run[:, 0].mean()],
        ):
            s, y = np.median(segment, axis=0)
            points.append((s, y - np.interp(s, stations, samples)))
    x, gap = np.asarray(points).T
    rate, offset = np.polyfit(x, gap, 1)
    side = np.sign(rate)
    if (
        abs(offset) > 0.5
        or abs(rate) < 0.035
        or abs(offset / rate) > 2
        or np.max(abs(gap - rate * x - offset)) > 0.35
        or np.min(side * np.diff(gap)) < -0.08
        or side * gap[-1] < 0.65
    ):
        return None
    # Transform the two fitted slopes to an included angle in the ground plane.
    slope = np.polyfit(
        stations[abs(stations) <= 2], np.asarray(samples)[abs(stations) <= 2], 1
    )[0]
    angle = abs(np.degrees(np.arctan(slope + rate) - np.arctan(slope)))
    return dict(
        side="left" if side > 0 else "right",
        angle_deg=float(angle),
        contact_m=float(-offset / rate),
        gap_m=gap.tolist(),
    )


def audit(p, cam=None):
    from lane_geo_training import Camera, records, junctions

    if cam is None:
        cam = Camera(p, allow_dated_lidar=True)
    curves = records(p)
    for j in junctions(p, curves):
        if j["kind"] != "diverge":
            continue
        q = j["xyz"]
        i = np.argmin(np.linalg.norm(cam.pose[:, 1:4] - q, axis=1))
        forward = (
            cam.pose[min(i + 5, len(cam.pose) - 1), 1:3] - cam.pose[max(i - 5, 0), 1:3]
        )
        solids = [
            (k, v)
            for k, n, v in curves
            if k in j["nearby_ids"] and n in ("白色实线15", "白色实线40", "黄色实线15")
        ]
        # A gap at the branch origin can put every dash outside the 0.8 m
        # junction search. Search by feature, preserving separate islands.
        groups = {}
        for k, n, v in curves:
            if n.startswith(("白色虚线", "黄色虚线")) and n[4:].isdigit():
                groups.setdefault(k, []).append(v)
        for key, islands in groups.items():
            if not any(np.linalg.norm(v - q, axis=1).min() <= 11 for v in islands):
                continue
            for main, solid in solids:
                result = branch_geometry(q, forward, solid, islands)
                if result:
                    yield dict(point=q, main_id=main, branch_id=key, **result)
