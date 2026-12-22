"""Experimental RGB candidate mining. No survey files, clipping of labels or automatic approvals."""

import os, json
from pathlib import Path
import numpy as np

if __package__:
    from .lane_structure import supported
    from .gnd_taxonomy import catalog, identity, VERSION, PAIR
else:
    from lane_structure import supported
    from gnd_taxonomy import catalog, identity, VERSION, PAIR


def axes(strokes):
    # Normalize coordinates to a common image height before pairing fragments.
    solid = []
    dash = []
    for s in strokes:
        if s.get("source") or s["color"] not in ("white", "yellow"):
            continue
        xy = np.asarray(s["points"], float)
        if len(xy) < 3 or np.ptp(xy[:, 1]) < 6:
            continue
        if s["style"] == "solid":
            solid.append(([s], xy))
        elif s["style"] == "dash_fragment":
            dash.append((s, xy))
    groups = []
    for s, xy in sorted(dash, key=lambda item: item[1][0, 1]):
        choices = []
        for i, (chain, pts) in enumerate(groups):
            gap = xy[0, 1] - pts[-1, 1]
            if s["color"] != chain[-1]["color"] or not 3 <= gap <= 95:
                continue
            slope, offset = np.polyfit(pts[-12:, 1], pts[-12:, 0], 1)
            error = np.median(abs(xy[:, 0] - slope * xy[:, 1] - offset))
            if error <= max(3, 0.11 * gap):
                choices.append((error, i))
        if choices:
            i = min(choices)[1]
            chain, pts = groups[i]
            groups[i] = (chain + [s], np.vstack([pts, xy]))
        else:
            groups.append(([s], xy))
    return solid + [(g, p) for g, p in groups if len(g) >= 2]


def boundary_groups(strokes):
    groups = axes(strokes)
    pairs = []
    for i, (a, pa) in enumerate(groups):
        for j, (b, pb) in enumerate(groups[:i]):
            if a[0]["color"] != b[0]["color"]:
                continue
            lo = max(pa[0, 1], pb[0, 1])
            hi = min(pa[-1, 1], pb[-1, 1])
            if hi - lo < 40:
                continue
            y = np.linspace(lo, hi, 20)
            dx = np.interp(y, pa[:, 1], pa[:, 0]) - np.interp(y, pb[:, 1], pb[:, 0])
            if np.min(dx) * np.max(dx) <= 0:
                continue
            gap = abs(dx)
            if not 3 <= np.median(gap) <= 33 or np.min(gap) < 1.5:
                continue
            # Stripe separation should scale with projected paint width.
            widths = np.array([s.get("width", 0) for s in a + b])
            if (
                widths.min() <= 0
                or not 0.85 <= np.median(gap) / np.median(widths) <= 4.2
            ):
                continue
            if np.percentile(abs(np.polyval(np.polyfit(y, gap, 1), y) - gap), 90) > 2.5:
                continue
            if gap[-1] < 0.78 * gap[0] or gap[-1] > 4 * gap[0]:
                continue
            pairs.append(
                (np.median(gap), i, j) if dx[0] < 0 else (np.median(gap), j, i)
            )
    used = set()

    def style(group):
        return "solid" if group[0]["style"] == "solid" else "dash"

    for _, i, j in sorted(pairs):
        if i in used or j in used:
            continue
        used.update([i, j])
        a, b = groups[i][0], groups[j][0]
        yield a + b, style(a) + "_" + style(b)
    for i, (g, pts) in enumerate(groups):
        if i not in used and np.ptp(pts[:, 1]) >= 55:
            yield g, style(g)


def refine_stroke(s, heat, rgb):
    """Recover undecided color only where both paint edges and the semantic head agree."""
    if s.get("source") or s["color"] != "unknown" or not s.get("width"):
        return s
    x, y = np.asarray(s["points"]).T
    if len(x) < 6:
        return s
    u = np.clip((x / 7.5).astype(int), 0, 127)
    v = np.clip(((y - 216) / 7.5).astype(int), 0, 35)
    i = int(s["style"] != "solid")
    white, yellow = heat[i, v, u], heat[i + 2, v, u]
    reach = max(4, round(s["width"] * 0.9))
    x, y = x.round().astype(int), y.round().astype(int)
    ok = (x >= reach) & (x < 960 - reach) & (y >= 0) & (y < 540)
    if ok.sum() < 6:
        return s
    r, c = y[ok], x[ok]
    mid = rgb[r, c].astype(float)
    lft = rgb[r, c - reach].astype(float)
    rgt = rgb[r, c + reach].astype(float)
    contrast = mid - np.maximum(lft, rgt)
    stripe = contrast.mean(1) >= 14
    warm = np.minimum(contrast[:, 0], contrast[:, 1]) - contrast[:, 2]
    white_votes = (
        stripe
        & (np.ptp(contrast, axis=1) < 22)
        & (white[ok] >= 0.65)
        & (yellow[ok] < 0.35)
    )
    yellow_votes = stripe & (warm >= 16) & (yellow[ok] >= 0.65) & (white[ok] < 0.35)
    for color, votes in [("white", white_votes), ("yellow", yellow_votes)]:
        if votes.mean() >= 0.6:
            return dict(s, color=color, color_source="edge-and-head")
    return s


def directed_edges(edge, strokes):
    """Directed marking segments, ordered from near to far in a forward camera."""
    if not edge.get("point_supported"):
        return None
    rel = edge["relation"]
    if rel == "transition_candidate":
        order = edge.get("order")
        if order not in ("dash_to_solid", "solid_to_dash"):
            return None
        groups = [[edge["solid"]], list(edge["dashes"])]
        groups.sort(
            key=lambda ids: -np.mean([p[1] for i in ids for p in strokes[i]["points"]])
        )
        if (groups[0] == [edge["solid"]]) != (order == "solid_to_dash"):
            return None
        return dict(incoming=[groups[0]], outgoing=[groups[1]])
    if rel not in ("fork_candidate", "merge_candidate"):
        return None
    k = edge["parent"]
    y = edge["point"][1]
    pts = strokes[k]["points"]
    # The same painted line continues through the junction. Split by side of
    # the node to avoid inventing a self-loop or a missing continuation.
    if not (min(p[1] for p in pts) < y < max(p[1] for p in pts)):
        return None
    branch = list(edge["branch"])
    if len(set(branch)) < 2 or k in branch:
        return None
    fork = rel == "fork_candidate"
    if any((np.mean([p[1] for p in strokes[i]["points"]]) < y) != fork for i in branch):
        return None
    result = dict(incoming=[[k]], outgoing=[[k]], split_at=edge["point"])
    result["outgoing" if fork else "incoming"].append(branch)
    return result


def proposals(graph, heat, shape, wanted, rgb=None):
    h, w = shape
    byid = {r["openlane"]: k for k, r in catalog().items() if r["openlane"]}

    def hit(label, points, score, reason):
        xy = np.asarray(points).reshape(-1, 2)
        box = np.clip(
            np.r_[xy.min(0) - 2, xy.max(0) + 2], 0, [w - 1, h - 1, w - 1, h - 1]
        ).astype(int)
        return dict(
            label=label,
            box=box.tolist(),
            score=float(score),
            definition=identity(label),
            verification=reason,
            version=VERSION,
            validated=False,
            region=True,
        )

    normalized = [
        dict(s, points=np.array(s["points"]) * [960 / w, 540 / h])
        for s in graph["strokes"]
    ]
    entries = graph["strokes"]
    if rgb is not None:
        normalized = [refine_stroke(s, heat, rgb) for s in normalized]
    claimed = set()
    for e in graph["relations"]:
        rel = e["relation"]
        if rel == "parallel":
            continue
        if rel == "tricolor_candidate":
            label = "三色线"
            ids = e["members"]
        elif rel == "double_yellow_candidate":
            label = "黄色双实线"
            ids = [e["left"], e["right"]]
        elif rel == "transition_candidate":
            if not e.get("point_supported") or e.get("order") not in (
                "dash_to_solid",
                "solid_to_dash",
            ):
                continue
            label = "虚转实" if e["order"] == "dash_to_solid" else "实转虚"
            ids = [e["solid"], *e["dashes"]]
        elif rel in ("fork_candidate", "merge_candidate"):
            if not e.get("point_supported") or e.get("side") not in ("left", "right"):
                continue
            label = ("左" if e["side"] == "left" else "右") + (
                "分叉" if rel == "fork_candidate" else "汇入"
            )
            ids = [e["parent"], *e["branch"]]
        else:
            continue
        if label not in wanted:
            continue
        points = [p for i in ids for p in entries[i]["points"]]
        # Geometry support measures visible samples, not a calibrated probability.
        result = hit(label, points, e.get("peak", min(0.99, len(points) / 75)), rel)
        result["members"] = ids
        if "point" in e:
            result["point"] = e["point"]
            result["geometry"] = [entries[i]["points"] for i in ids]
            result["topology_candidate"] = directed_edges(e, entries)
            if "side" in e:
                result["direction"] = e["side"]
            if "order" in e:
                result["order"] = e["order"]
        yield result
        claimed.add(label)
    for group, pattern in boundary_groups(normalized):
        color = group[0]["color"]
        code = next(
            i for i, spec in PAIR.items() if spec == dict(color=color, pattern=pattern)
        )
        label = byid[code]
        if label not in wanted or label in claimed:
            continue
        scores = []
        for s in group:
            x, y = np.asarray(s["points"]).T
            k = (2 if color == "yellow" else 0) + int(s["style"] != "solid")
            ix = np.clip((x / 7.5).astype(int), 0, 127)
            iy = np.clip(((y - 216) / 7.5).astype(int), 0, 35)
            scores.append(float(np.quantile(heat[k, iy, ix], 0.75)))
        if min(scores) < 0.65:
            continue
        points = [p for s in group for p in entries[s["id"]]["points"]]
        yield hit(label, points, min(scores), "paint-and-shape")
    import cv2

    for k, label in [
        (4, "人行横道线"),
        (5, "停止线"),
        (6, "纵向减速标线（鱼骨线）"),
        (7, "导流区边界"),
    ]:
        if label not in wanted:
            continue
        plane = heat[k]
        _, _, stats, _ = cv2.connectedComponentsWithStats(
            (plane > 0.65).astype(np.uint8)
        )
        for x, y, a, b, n in stats[1:]:
            if n < 8 or (k in (4, 5) and a < 2 * b) or (k == 6 and b < 5):
                continue
            confirmed = k not in (5, 6) or (
                rgb is not None
                and supported(
                    rgb, k, [x * 7.5, 216 + y * 7.5, (x + a) * 7.5, 216 + (y + b) * 7.5]
                )
            )
            if k == 5 and not confirmed:
                continue
            candidate = hit(
                label,
                [
                    [x * w / 128, (y / 72 + 0.4) * h],
                    [(x + a) * w / 128, ((y + b) / 72 + 0.4) * h],
                ],
                plane[y : y + b, x : x + a].max(),
                "semantic-region",
            )
            if k in (5, 6):
                candidate.update(
                    structure_supported=confirmed,
                    priority=confirmed,
                    weak_context=not confirmed,
                )
            yield candidate


class RoadPaint:
    def __init__(self, wanted):
        import torch
        from lane_multitask import network, LABELS
        from perception_lane_fork import ForkDetector

        self.wanted = set(wanted)
        self.det = ForkDetector(os.environ["UE5_LANE_FORK_WEIGHTS"])
        if os.environ.get("UE5_GND_STYLE"):
            style = torch.load(
                os.environ["UE5_GND_STYLE"], map_location="cpu", weights_only=True
            )
            self.det.net.load_state_dict(style["lanes"], strict=True)
            self.det.net.eval()
        self.palette = json.loads(Path(os.environ["UE5_GND_PALETTE"]).read_text())
        state = torch.load(
            os.environ["UE5_GND_HEADS"], map_location="cpu", weights_only=True
        )
        if tuple(state["labels"]) != LABELS or self.det.edge_net is None:
            raise ValueError("incompatible GND weights")
        self.net = network()
        self.net.load_state_dict(state["net"])
        self.net.eval()

    def match(self, images):
        import cv2
        from lane_net import probabilities
        from lane_multitask import predict
        from lane_instances import instances

        result = []
        for i in range(0, len(images), 4):
            batch = images[i : i + 4]
            gray = [np.asarray(im.convert("L")) for im in batch]
            heat = predict(
                self.net, [np.asarray(im.convert("RGB"))[:, :, ::-1] for im in batch]
            )
            for im, main, edge, hm in zip(
                batch,
                probabilities(self.det.net, gray),
                probabilities(self.det.edge_net, gray),
                heat,
            ):
                graph = instances(
                    im, np.concatenate([main[:4], edge[4:5]]), self.palette, hm
                )
                result.append(
                    list(
                        proposals(
                            graph,
                            hm,
                            (im.height, im.width),
                            self.wanted,
                            cv2.resize(
                                np.asarray(im.convert("RGB")),
                                (960, 540),
                                interpolation=cv2.INTER_AREA,
                            ),
                        )
                    )
                )
        return result
