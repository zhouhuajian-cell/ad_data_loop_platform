"""Only accept transitions supported by actual ordered painted segments."""

import numpy as np


def transition_edges(strokes):
    # Input axes sorted far-to-near, canonical 960x540. A valid transition
    # must line up with two distinct dashes, and cannot overlap the solid.
    for i, (kind, (sy, sx, sw)) in enumerate(strokes):
        if kind != "solid" or len(sy) < 40:
            continue
        for direction in (1, -1):
            endpoint = -1 if direction > 0 else 0
            sl = slice(-28, None) if direction > 0 else slice(0, 28)
            slope, offset = np.polyfit(sy[sl], sx[sl], 1)
            if np.median(np.abs(sx[sl] - (sy[sl] * slope + offset))) > 2.5:
                continue
            candidates = []
            for j, (style, (dy, dx, dw)) in enumerate(strokes):
                if style != "dash_fragment" or len(dy) < 5:
                    continue
                gap = (dy[0 if direction > 0 else -1] - sy[endpoint]) * direction
                if not 2 <= gap <= 100:
                    continue
                error = np.abs(dx - (slope * dy + offset))
                if np.median(error) > max(3, 0.6 * np.median(dw)):
                    continue
                if abs(dx[-1] - dx[0] - slope * (dy[-1] - dy[0])) > max(
                    4, np.median(dw)
                ):
                    continue
                if not 0.33 < np.median(dw) / np.median(sw[sl]) < 3:
                    continue
                candidates.append((gap, j, dy, dx))
            if len(candidates) < 2:
                continue
            a, b = sorted(candidates, key=lambda v: v[0])[:2]
            space = b[0] - a[0] - np.ptp(a[2])
            if not 3 <= space <= 4 * len(a[2]) or not 0.25 <= a[0] / space <= 4:
                continue
            if not 0.4 <= len(b[2]) / len(a[2]) <= 2.5:
                continue
            yield dict(
                relation="transition_candidate",
                solid=i,
                dashes=[a[1], b[1]],
                order="dash_to_solid" if direction > 0 else "solid_to_dash",
                point=[float(sx[endpoint]), float(sy[endpoint])],
            )


def supported_points(heat, edges):
    # This model only localizes map points. Geometry supplies identity and type.
    ids = {"transition_candidate": 10, "fork_candidate": 8, "merge_candidate": 9}
    for edge in edges:
        k = ids.get(edge["relation"])
        if k is None:
            continue
        x, y = edge["point"]
        u, v = int(x / 7.5), int((y - 216) / 7.5)
        if not (0 <= u < 128 and 0 <= v < 36):
            continue
        patch = heat[k, max(0, v - 2) : v + 3, max(0, u - 2) : u + 3]
        if np.count_nonzero(patch > 0.65) >= 5:
            yield dict(edge, peak=float(patch.max()))


def topology_edges(strokes):
    from perception_lane_fork import mask_pairs

    for reverse in (False, True):
        parts = (
            [(kind, (540 - y[::-1], x[::-1], w[::-1])) for kind, (y, x, w) in strokes]
            if reverse
            else strokes
        )
        solids = [v for kind, v in parts if kind == "solid"]
        fragments = [v for kind, v in parts if kind == "dash_fragment"]
        index = {id(v[0]): i for i, (_, v) in enumerate(parts)}
        for side, sy, sx, sw, a, b, join, rate in mask_pairs(solids, fragments):
            if not sy[0] <= join <= sy[-1] or rate < 0.18:
                continue
            branch = [index[id(b[0])], index[id(a[0])]]
            yield dict(
                relation="merge_candidate" if reverse else "fork_candidate",
                parent=index[id(sy)],
                branch=branch[::-1] if reverse else branch,
                side="left" if side < 0 else "right",
                point=[
                    float(np.interp(join, sy, sx)),
                    float(540 - join if reverse else join),
                ],
            )
