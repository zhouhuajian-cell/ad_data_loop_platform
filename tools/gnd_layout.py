"""World-fixed road paint recipes. Geometry uses forward metres and left-positive offsets."""

import math
from pathlib import Path
import cv2
import numpy as np

if __package__:
    from .gnd_taxonomy import description
else:
    from gnd_taxonomy import description
VERSION = "gnd-layout-1.0-rc2"
COLORS = {
    "white": (226, 230, 229),
    "yellow": (45, 185, 226),
    "blue": (210, 136, 58),
    "green": (91, 177, 68),
    "red": (54, 64, 201),
}
TYPES = (
    "paired",
    "corridor",
    "gore",
    "fork",
    "merge",
    "transition",
    "tricolor",
    "longitudinal",
    "double_yellow",
    "zebra",
    "stop",
    "solid",
    "dash",
)


def validate(spec):
    if not isinstance(spec, dict) or spec.get("kind") not in TYPES:
        raise ValueError("invalid marking kind")
    bounds = dict(
        start=(4, 65, 16),
        offset=(-8, 8, -1.6),
        angle=(6, 55, 24),
        width=(0.08, 0.45, 0.16),
        length=(6, 60, 25),
        dash=(0.5, 8, 2),
        gap=(0.4, 12, 2),
        wear=(0, 0.85, 0.12),
        spacing=(0.08, 0.75, 0.16),
    )
    if set(spec) - set(bounds) - {"kind", "side", "order", "color", "bands", "pattern"}:
        raise ValueError("unknown layout parameter")
    s = dict(
        kind=spec["kind"],
        pattern=spec.get("pattern", "dash_solid"),
        side=spec.get("side", "right"),
        order=spec.get("order", "solid_to_dash"),
        color=spec.get("color", "white"),
        bands=spec.get("bands", ["blue", "yellow", "green"]),
    )
    if (
        s["side"] not in ("left", "right")
        or s["pattern"] not in ("solid_solid", "dash_dash", "dash_solid", "solid_dash")
        or s["color"] not in ("white", "yellow")
        or s["order"] not in ("solid_to_dash", "dash_to_solid")
        or not isinstance(s["color"], str)
        or s["color"] not in COLORS
    ):
        raise ValueError("invalid direction or color")
    if (
        not isinstance(s["bands"], list)
        or len(s["bands"]) != 3
        or not all(isinstance(c, str) and c in COLORS for c in s["bands"])
        or len(set(s["bands"])) != 3
    ):
        raise ValueError("expected three distinct paint colors")
    for k, (lo, hi, d) in bounds.items():
        v = spec.get(k, d)
        if type(v) not in (int, float) or not lo <= v <= hi:
            raise ValueError("invalid " + k)
        s[k] = float(v)
    return s


def build(spec, path, smax):
    s = validate(spec)
    k = s["kind"]
    a = s["start"]
    y = s["offset"]
    w = s["width"]
    end = a + s["length"]
    if end > smax:
        raise ValueError("layout extends beyond trajectory")
    lines = []
    nodes = []
    relations = []

    def point(t, l):
        p, d = path(t)
        return p + np.array([-d[1], d[0], 0]) * l

    def add(
        start, stop, lat=y, style="solid", color=None, width=w, shift=0, period=None
    ):
        axis = np.linspace(
            start, stop, max(2, int(math.ceil((stop - start) / 0.16)) + 1)
        )
        xyz = np.array(
            [point(t, lat + shift * (t - start) / (stop - start)) for t in axis]
        )
        ds = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xyz, axis=0), axis=1))]
        if not np.isfinite(xyz).all() or np.min(np.diff(ds)) <= 0:
            raise ValueError("degenerate geometry")
        if style == "dash" or period:
            on, off = period or (s["dash"], s["gap"])
            runs = [
                [float(q), min(float(q + on), float(ds[-1]))]
                for q in np.arange(0, ds[-1], on + off)
                if ds[-1] - q > 0.05
            ]
        else:
            runs = [[0, float(ds[-1])]]
        i = len(lines) + 1
        lines.append(
            dict(
                id=i,
                style=style,
                color=color or s["color"],
                width=width,
                xyz=xyz.tolist(),
                paint_m=runs,
                predecessors=[],
                successors=[],
            )
        )
        return i

    def connect(incoming, outgoing):
        for i in incoming:
            lines[i - 1]["successors"].extend(outgoing)
        for i in outgoing:
            lines[i - 1]["predecessors"].extend(incoming)
        nodes.append(
            dict(
                id=len(nodes) + 1,
                kind=k,
                xyz=point(a, y).tolist(),
                incoming=incoming,
                outgoing=outgoing,
            )
        )

    if k in ("fork", "merge", "transition"):
        flip = k == "transition" and s["order"] == "dash_to_solid"
        before = add(max(0.5, a - s["length"]), a, style="dash" if flip else "solid")
        after = add(a, end, style="dash" if k == "transition" and not flip else "solid")
        inc = [before]
        out = [after]
        if k != "transition":
            delta = 1 if s["side"] == "left" else -1
            slope = math.tan(math.radians(s["angle"]))
            length = min(
                s["length"], 5.5 / slope, a - 0.5 if k == "merge" else s["length"]
            )
            if k == "fork":
                out.append(
                    add(a, a + length, shift=delta * slope * length, style="dash")
                )
            else:
                inc.append(
                    add(
                        a - length,
                        a,
                        lat=y + delta * slope * length,
                        shift=-delta * slope * length,
                        style="dash",
                    )
                )
        connect(inc, out)
    elif k in ("paired", "corridor"):
        sep = w + s["spacing"] if k == "paired" else 3.5
        ids = [
            add(a, end, y + (0.5 - i) * sep, style=style)
            for i, style in enumerate(s["pattern"].split("_"))
        ]
        relations.append(
            dict(
                kind="boundary_pair" if k == "paired" else "lane_boundaries",
                left_to_right=ids,
            )
        )
    elif k == "gore":
        spread = min(3.0, s["length"] * 0.25)
        edges = [add(a, end, y, shift=sign * spread) for sign in (1, -1)]
        bars = []
        for t in np.arange(2.0, s["length"] - 0.5, 1.5):
            half = spread * t / s["length"] - w
            if half > 0.1:
                bars.append(
                    add(
                        a + t,
                        a + t + 0.45,
                        y + half,
                        style="hatch",
                        width=w,
                        shift=-2 * half,
                    )
                )
        relations.append(dict(kind="gore", left_to_right=edges, fill=bars))
    elif k in ("tricolor", "double_yellow"):
        cols = s["bands"] if k == "tricolor" else ["yellow"] * 2
        ids = [
            add(a, end, y + ((len(cols) - 1) / 2 - i) * (w + s["spacing"]), color=c)
            for i, c in enumerate(cols)
        ]
        relations.append(dict(kind="parallel", left_to_right=ids))
    elif k == "longitudinal":
        ids = []
        for sign in [1, -1]:
            line = add(a, end, y + sign * 1.75)
            marks = add(
                a,
                end,
                y + sign * (1.75 - w - 0.16),
                style="diamond",
                width=0.30,
                period=(1.1, 1.25),
            )
            relations.append(dict(kind="inside", boundary=line, markings=marks))
            ids.append(line)
        relations.append(dict(kind="parallel", left_to_right=ids))
    elif k == "zebra":
        ids = [
            add(a, a + 4, y + v, "crosswalk", width=0.45)
            for v in np.arange(4.5, -4.6, -0.9)
        ]
        relations.append(dict(kind="parallel", left_to_right=ids))
    elif k == "stop":
        add(a, a + 0.4, y, "stop", width=3.5)
    else:
        add(a, end, style=k)
    return dict(
        version=VERSION,
        definition=description(s),
        spec=s,
        lines=lines,
        nodes=nodes,
        relations=relations,
    )


def project(graph, shape, K, Tcb, Twb):
    h, w = shape[:2]
    tf = np.linalg.inv(Twb @ Tcb)

    def uv(points):
        cam = points @ tf[:3, :3].T + tf[:3, 3]
        q = cam @ K.T
        return q[:, :2] / np.maximum(q[:, 2:], 1), cam[:, 2]

    ids = np.zeros((h, w), np.uint16)
    rgb = np.zeros((h, w, 3), np.uint8)
    alpha = np.zeros((h, w), np.uint8)
    projected = []
    for line in graph["lines"]:
        pts = np.array(line["xyz"])
        ds = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        q, z = uv(pts)
        projected.append(
            dict(
                id=line["id"],
                uv=[v.tolist() if depth >= 1 else None for v, depth in zip(q, z)],
            )
        )
        rng = np.random.default_rng(line["id"])
        for a, b in line["paint_m"]:
            u = np.linspace(a, b, max(3, int(math.ceil((b - a) / 0.17)) + 1))
            center = np.stack([np.interp(u, ds, col) for col in pts.T], axis=1)
            tang = np.gradient(center, axis=0)
            normal = np.stack([-tang[:, 1], tang[:, 0], np.zeros(len(u))], axis=1)
            normal *= (
                line["width"]
                * 0.5
                / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-6)
            )
            if line["style"] == "diamond":
                normal *= (1 - abs(2 * (u - a) / (b - a) - 1))[:, None]
            l, lz = uv(center + normal)
            r, rz = uv(center - normal)
            for j in range(len(u) - 1):
                strength = int(255 * (1 - graph["spec"]["wear"] * rng.random()))
                if min(*lz[j : j + 2], *rz[j : j + 2]) < 1:
                    continue
                quad = np.rint([l[j], l[j + 1], r[j + 1], r[j]]).astype(np.int32)
                if (
                    quad[:, 0].max() < 0
                    or quad[:, 1].max() < 0
                    or quad[:, 0].min() >= w
                    or quad[:, 1].min() >= h
                ):
                    continue
                cv2.fillConvexPoly(ids, quad, line["id"])
                cv2.fillConvexPoly(rgb, quad, COLORS[line["color"]])
                cv2.fillConvexPoly(alpha, quad, strength)
    nodes = []
    for node in graph["nodes"]:
        q, z = uv(np.array([node["xyz"]]))
        nodes.append(dict(id=node["id"], uv=q[0].tolist() if z[0] >= 1 else None))
    return rgb, alpha, ids, dict(lines=projected, nodes=nodes)


def annotate(graph, info, ids, mask, protected, out, stem):
    from scipy.ndimage import distance_transform_edt

    visible = mask > 0
    if np.any(visible & protected):
        raise ValueError("paint over protected pixels")
    if visible.any():
        dist, ix = distance_transform_edt(ids == 0, return_indices=True)
        if np.any(dist[visible] > 4):
            raise ValueError("unattributed paint")
        ids[visible] = ids[tuple(a[visible] for a in ix)]
    ids[~visible] = 0
    if not np.array_equal(ids != 0, visible) or ids.max() > len(graph["lines"]):
        raise ValueError("instance mismatch")
    for line in info["lines"]:
        line["pixels"] = int(np.count_nonzero(ids == line["id"]))
        line["visible_samples"] = []
        for j, v in enumerate(line["uv"]):
            if v is None:
                continue
            x, y = map(round, v)
            if (
                0 <= x < ids.shape[1]
                and 0 <= y < ids.shape[0]
                and ids[y, x] == line["id"]
            ):
                line["visible_samples"].append(j)
    for node in info["nodes"]:
        node["visible"] = False
        if node["uv"] is not None:
            x, y = map(round, node["uv"])
            node["visible"] = bool(
                0 <= x < ids.shape[1] and 0 <= y < ids.shape[0] and ids[y, x]
            )
    folder = Path(out) / "instances"
    folder.mkdir(exist_ok=True)
    if not cv2.imwrite(str(folder / (stem + ".png")), ids):
        raise IOError(stem)
    info.update(
        width=int(ids.shape[1]),
        height=int(ids.shape[0]),
        instance_mask="instances/" + stem + ".png",
        world="layout.json",
        version=VERSION,
    )
    return np.array(
        [0] + [2 if line["style"] == "dash" else 1 for line in graph["lines"]], np.uint8
    )[ids]


def overlay(info):
    """Compact visible strokes, preserving gaps at occlusions and dashed intervals."""
    runs = []
    for line in info["lines"]:
        current = []
        last = None
        for j in line["visible_samples"]:
            if last is None or j != last + 1:
                current = []
                runs.append(dict(id=line["id"], points=current))
            current.append([round(c) for c in line["uv"][j]])
            last = j
    for run in runs:
        pts = run["points"]
        run["points"] = pts[:-1:4] + pts[-1:]
    return dict(
        lines=[v for v in runs if len(v["points"]) >= 2],
        nodes=[n["uv"] for n in info["nodes"] if n["visible"]],
        width=info["width"],
        height=info["height"],
    )
