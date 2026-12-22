"""Experimental original-image lane instances. No map or annotation access."""

import numpy as np
from lane_paint import classify, multicolor, double_yellow
from lane_color_bands import tricolor


def pair_relation(a, b):
    # Canonical image coordinates. Compare gap to stripe width, not raw pixel gap.
    y, x, w = a
    z, u, v = b
    common, i, j = np.intersect1d(y, z, return_indices=True)
    if len(common) < 18 or np.ptp(common) < 38:
        return
    gap = u[j] - x[i]
    width = (w[i] + v[j]) * 0.5
    if np.min(gap) <= 0 or np.median(width) < 2:
        return
    d = gap / width
    if np.median(d) > 4.5 or np.min(d) < 0.8:
        return
    if np.percentile(d, 90) - np.percentile(d, 10) > 1.25:
        return
    return "parallel"


def instances(image, prob, weights, heat=None):
    from perception_lane_fork import segments
    from lane_net import infer_mask

    mask = infer_mask(prob)
    rgb = np.asarray(image.convert("RGB"))
    h, w = rgb.shape[:2]
    strokes = []
    for typ, items in zip(("solid", "dash_fragment"), segments(mask[216:486])):
        for y, x, width in items:
            if (
                len(y) < (52 if typ == "solid" else 9)
                or not 2 <= np.median(width) <= 32
            ):
                continue
            if np.ptp(x) > len(y) * 3:
                continue
            if prob.shape[0] >= 5 and np.mean(prob[4, y, x.astype(int)]) > 0.25:
                continue
            strokes.append((typ, (y + 216, x, width)))
    strokes.sort(key=lambda a: a[1][1].mean())
    nodes = []
    for i, (typ, (y, x, width)) in enumerate(strokes):
        xy = np.rint(np.stack([x * w / 960, y * h / 540], axis=1)).astype(int)
        bands = multicolor(rgb, xy, width * w / 960)
        color = "tricolor_candidate" if bands else classify(rgb, xy, weights)
        nodes.append(
            dict(
                id=i,
                style=typ,
                width=float(np.median(width)),
                color=color,
                bands=bands,
                points=xy[:: max(1, len(xy) // 16)].tolist(),
            )
        )
    edges = []
    for i, (typ, a) in enumerate(strokes):
        for j in range(i + 1, len(strokes)):
            if pair_relation(a, strokes[j][1]):
                edges.append(dict(left=i, right=j, relation="parallel"))
    from lane_transitions import topology_edges, transition_edges, supported_points

    for edge in [*topology_edges(strokes), *transition_edges(strokes)]:
        # A missing point response cannot veto the separate temporal detector.
        # Keep geometry-only suggestions distinct from corroborated evidence.
        if heat is not None:
            match = next(supported_points(heat, [edge]), None)
            edge = dict(match or edge, point_supported=match is not None)
        x, y = edge["point"]
        edges.append(dict(edge, point=[round(x * w / 960), round(y * h / 540)]))
    for pair in double_yellow(rgb):
        start = len(nodes)
        for points in pair:
            nodes.append(
                dict(
                    id=len(nodes),
                    style="solid",
                    color="yellow",
                    points=points[::4].tolist(),
                    source="paired_paint",
                )
            )
        edges.append(
            dict(left=start, right=start + 1, relation="double_yellow_candidate")
        )
    for group in tricolor(rgb):
        ids = []
        for color, points in zip(group["bands"], group["polylines"]):
            ids.append(len(nodes))
            nodes.append(
                dict(
                    id=len(nodes),
                    style="solid",
                    color=color,
                    points=points,
                    source="ordered_bands",
                )
            )
        edges.append(
            dict(relation="tricolor_candidate", members=ids, support=group["support"])
        )
    return dict(strokes=nodes, relations=edges)


def replay():
    """Read a flat list of original paths, emit review evidence to stdout."""
    import argparse
    import json
    from pathlib import Path
    import cv2
    from PIL import Image
    from validate_lane_raw import package_key, paired_packages

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--paired", action="append", required=True)
    parser.add_argument("--training", type=Path, required=True)
    parser.add_argument("--bundle")
    parser.add_argument("--paint", type=Path)
    parser.add_argument("--points", type=Path)
    args = parser.parse_args()
    if args.points:
        if not args.bundle:
            parser.error("--points requires --bundle and --paint")
        import torch
        from lane_multitask import LABELS, network, predict

        state = torch.load(args.points, map_location="cpu", weights_only=True)
        if tuple(state["labels"]) != LABELS:
            parser.error("Incompatible point labels")
        net = network()
        net.load_state_dict(state["net"])
        net.eval()

    if bool(args.bundle) != bool(args.paint):
        parser.error("Supply both model files or neither")
    exclude = {package_key(p) for p in json.loads(args.training.read_text())}
    for filename in args.paired:
        exclude.update(paired_packages(filename))
    paths = [Path(p) for p in json.loads(args.manifest.read_text())]
    if len(set(paths)) != len(paths) or not paths:
        raise ValueError("Empty or duplicate paths")
    for p in paths:
        if (
            p.parent.name not in {"img_ori", "cam_st_x2f_front"}
            or p.suffix.lower() != ".jpg"
            or not p.is_absolute()
            or p.resolve() != p
            or package_key(p.parent.parent) in exclude
            or {"seg_lane", "seg_line", "seg_raw"} & {part.lower() for part in p.parts}
        ):
            raise ValueError(str(p))
    if args.bundle:
        from perception_lane_fork import ForkDetector
        from lane_net import probabilities

        detector = ForkDetector(args.bundle)
        weights = json.loads(args.paint.read_text())
    for p in paths:
        if args.bundle:
            with Image.open(p) as source:
                image = source.convert("RGB")
            frame = np.asarray(image.convert("L"))
            main = next(probabilities(detector.net, [frame]))
            edge = next(probabilities(detector.edge_net, [frame]))
            heat = (
                predict(net, [np.asarray(image)[:, :, ::-1]])[0]
                if args.points
                else None
            )
            result = instances(
                image, np.concatenate((main[:4], edge[4:5])), weights, heat
            )
        else:
            rgb = cv2.imread(str(p), cv2.IMREAD_REDUCED_COLOR_2)
            if rgb is None:
                raise ValueError(str(p))
            result = {
                "double_yellow_candidates": [
                    [(line[::4] * 2).tolist() for line in pair]
                    for pair in double_yellow(rgb[:, :, ::-1])
                ]
            }
        print(json.dumps({"path": str(p), **result}), flush=True)


if __name__ == "__main__":
    replay()
