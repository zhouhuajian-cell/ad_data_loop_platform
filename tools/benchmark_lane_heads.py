"""Freeze raw-image predictions before running survey-based scoring."""

import json
from pathlib import Path
import cv2, numpy as np
from lane_multitask import LABELS, network, predict
from validate_lane_raw import package_key, paired_packages

MIN_PR = 0.85


def components(heat):
    for k, plane in enumerate(heat):
        _, _, stats, _ = cv2.connectedComponentsWithStats(
            (plane > 0.65).astype(np.uint8)
        )
        for x, y, w, h, a in stats[1:]:
            if a >= (5 if k >= 8 else 8):
                yield [
                    k,
                    int(x),
                    int(y),
                    int(w),
                    int(h),
                    round(float(plane[y : y + h, x : x + w].max()), 4),
                ]


def release_metrics(counts):
    # A missing denominator is unknown. Never count an unobserved class as passing.
    required = set(LABELS) | {
        "tricolor",
        "night_double_yellow",
        "large_angle_fork",
        "far_tricolor",
        "topology_edges",
        "white_double_solid",
        "white_double_dash",
        "yellow_double_solid",
        "yellow_double_dash",
        "white_dash_solid",
        "white_solid_dash",
        "yellow_dash_solid",
        "yellow_solid_dash",
        "left_fork",
        "right_fork",
        "left_merge",
        "right_merge",
        "dash_to_solid",
        "solid_to_dash",
        "worn_fork",
        "far_fork",
        "left_curb",
        "right_curb",
        "corridor_dash_solid",
        "corridor_solid_dash",
        "corridor_solid_solid",
        "corridor_dash_dash",
    }
    result = {}
    for name in sorted(required | set(counts)):
        row = counts.get(name, (0, 0, 0))
        if any(
            not isinstance(v, (int, np.integer)) or isinstance(v, bool) for v in row
        ):
            raise ValueError("integer counts expected")
        tp, fp, fn = map(int, row)
        if min(tp, fp, fn) < 0:
            raise ValueError("negative counts")
        p = tp / (tp + fp) if tp + fp else None
        r = tp / (tp + fn) if tp + fn else None
        result[name] = dict(
            tp=tp,
            fp=fp,
            fn=fn,
            precision=p,
            recall=r,
            passed=p is not None and r is not None and min(p, r) >= MIN_PR,
        )
    return result


def infer(manifest, models, out, *, full=False):
    import torch

    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    nets = []
    seen = set()
    for model in models:
        seen.update(paired_packages(model + ".jsonl"))
        state = torch.load(model, map_location="cpu", weights_only=True)
        assert tuple(state["labels"]) == LABELS
        net = network()
        net.load_state_dict(state["net"])
        nets.append(net.eval())
    with open(out, "x") as log:
        for folder in json.load(open(manifest)):
            root = Path(folder) / "img_ori"
            if (
                not root.is_absolute()
                or root.resolve() != root
                or package_key(folder) in seen
            ):
                raise ValueError(folder)
            seen.add(package_key(folder))
            files = sorted(
                p
                for p in root.iterdir()
                if p.suffix.lower() in (".jpg", ".jpeg", ".png")
            )
            if any(p.is_symlink() or not p.is_file() for p in files):
                raise ValueError("unsafe source")
            if not files:
                if full:
                    raise ValueError(f"missing originals: {folder}")
                print("missing", folder, flush=True)
                continue
            sample = (
                files
                if full
                else [
                    files[j]
                    for j in np.linspace(
                        0, len(files) - 1, min(80, len(files)), dtype=int
                    )
                ]
            )
            for i in range(0, len(sample), 8):
                paths = sample[i : i + 8]
                ims = [cv2.imread(str(p)) for p in paths]
                if any(im is None for im in ims):
                    raise ValueError(paths)
                predictions = [predict(net, ims) for net in nets]
                for path, im, *maps in zip(paths, ims, *predictions):
                    print(
                        json.dumps(
                            [
                                str(path),
                                im.shape[:2],
                                *[list(components(z)) for z in maps],
                            ]
                        ),
                        file=log,
                    )
            log.flush()
            print("predicted", folder, len(sample), flush=True)


def score(filename):
    from train_lane_multitask import targets
    from lane_geo_training import Camera
    from itertools import groupby

    totals = None
    valid = 0
    seen = set()
    for p, group in groupby(
        map(json.loads, open(filename)), key=lambda row: Path(row[0]).parent.parent
    ):
        try:
            cam = Camera(p, allow_dated_lidar=True)
            xyz, t = targets(p)
        except (ValueError, OSError, StopIteration, KeyError) as exc:
            print("unscored", p, type(exc).__name__)
            continue
        poses = {"%.3f" % row[0]: row for row in cam.pose}
        for path, shape, *runs in group:
            if path in seen:
                raise ValueError("duplicate validation frame")
            seen.add(path)
            if shape != [cam.h, cam.w] or Path(path).stem not in poses:
                continue
            ix, uv = cam.project(xyz, poses[Path(path).stem])
            if len(ix) < 60:
                continue
            valid += 1
            if totals is None:
                totals = np.zeros((len(runs), len(LABELS), 3), int)
            points = (uv / [cam.w, cam.h] - [0, 0.4]) * [128, 72]
            for k in range(len(LABELS)):
                pts = points[t[ix] == k]
                if k < 8 and 0 < len(pts) < 8:
                    continue
                for i, hits in enumerate(runs):
                    pred = [a for a in hits if a[0] == k]
                    matched = any(
                        np.any(
                            (
                                np.abs(pts - [x + w / 2, y + h / 2])
                                <= [w / 2 + 2, h / 2 + 2]
                            ).all(1)
                        )
                        for _, x, y, w, h, _ in pred
                    )
                    totals[i, k] += [
                        int(matched),
                        int(bool(pred) and not matched),
                        int(len(pts) > 0 and not matched),
                    ]
    print("scoreable", valid)
    if totals is None:
        raise ValueError("no matching ground truth")
    for k, name in enumerate(LABELS):
        print(name, totals[:, k].tolist())
    reports = [release_metrics(dict(zip(LABELS, row))) for row in totals]
    Path(str(filename) + ".metrics.json").write_text(
        json.dumps(
            dict(
                scoreable=valid,
                minimum_precision_recall=MIN_PR,
                complete_by_model=[
                    all(v["passed"] for v in report.values()) for report in reports
                ],
                scoring="projected-frame-presence",
                reports=reports,
                formal_validation=False,
            ),
            indent=2,
        )
    )
    return reports


if __name__ == "__main__":
    import sys

    if sys.argv[1] == "score":
        score(sys.argv[2])
    else:
        infer(sys.argv[1], sys.argv[3:], sys.argv[2], full=True)
