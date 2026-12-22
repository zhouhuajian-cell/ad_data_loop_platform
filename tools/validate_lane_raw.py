"""CPU-only, image-only replay. Truth manifests are scored after inference."""

import argparse
import json
import os
import sys
from pathlib import Path, PurePosixPath


def package_key(name):
    """Match a dated pack across CIFS aliases, drive letters and Linux mounts."""
    p = PurePosixPath(str(name).replace("\\", "/"))
    return tuple(s.casefold() for s in p.parts[-2:])


def paired_packages(manifest):
    keys = set()
    with Path(manifest).open(encoding="utf-8-sig") as rows:
        for line in rows:
            p = PurePosixPath(json.loads(line).replace("\\", "/"))
            if p.parent.name != "img_ori" or p.suffix.lower() != ".jpg":
                raise ValueError(f"Not an original training frame: {p}")
            keys.add(package_key(p.parent.parent))
    return keys


def score(truth, predicted):
    # Locations are reviewed separately. Count at most one fork per side per image.
    tp = len(truth & predicted)
    return dict(
        tp=tp,
        fp=len(predicted - truth),
        fn=len(truth - predicted),
        precision=tp / len(predicted) if predicted else None,
        recall=tp / len(truth) if truth else None,
    )


def metrics(truth, predicted):
    result = score(truth, predicted)
    result["by_direction"] = {
        side: score(
            {e for e in truth if e[2] == side}, {e for e in predicted if e[2] == side}
        )
        for side in ("left", "right")
    }
    # A metric check is not evidence of held-out data or of correct localization.
    result["meets_85_pct"] = all(
        result[k] is not None and result[k] >= 0.85 for k in ("precision", "recall")
    )
    result["above_95_pct"] = all(
        result[k] is not None and result[k] > 0.95 for k in ("precision", "recall")
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("windows", help="JSON list of lists of absolute JPEG paths")
    parser.add_argument("weights")
    parser.add_argument("training", help="JSON list of training package directories")
    parser.add_argument(
        "--paired",
        action="append",
        default=[],
        help="Extra JSONL training frame manifest",
    )
    parser.add_argument(
        "--truth",
        help="JSON list of [window, first, last, direction], inclusive, zero-based",
    )
    args = parser.parse_args()
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    import cv2
    import torch
    from PIL import Image
    from perception_lane_fork import ForkDetector, VERSION

    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    detector = ForkDetector(args.weights)
    train = {Path(p).resolve() for p in json.loads(Path(args.training).read_text())}
    exclude = {package_key(p) for p in train}
    for filename in args.paired:
        exclude.update(paired_packages(filename))
    windows = [[Path(p) for p in g] for g in json.loads(Path(args.windows).read_text())]
    if not windows or not all(windows):
        raise ValueError("Empty validation window")
    dirs = {g[0].parent for g in windows}
    seen = set()
    for group in windows:
        if group != sorted(group):
            raise ValueError("Frames must be in chronological order")
        for p in group:
            if (
                p.parent != group[0].parent
                or p.parent.name not in {"img_ori", "cam_st_x2f_front"}
                or not p.is_absolute()
                or p.suffix.lower() != ".jpg"
                or p.resolve() != p
                or p.parent.parent in train
                or package_key(p.parent.parent) in exclude
                or p in seen
            ):
                raise ValueError(f"Invalid or overlapping frame: {p}")
            seen.add(p)

    def guard(event, args):
        if event not in ("open", "os.listdir", "os.scandir") or not args:
            return
        p = Path(str(args[0]))
        if {"seg_lane", "seg_line", "seg_raw"} & {s.casefold() for s in p.parts}:
            raise PermissionError(p)
        if Path("/mnt") in p.parents or any(d in p.parents for d in dirs):
            if (
                event != "open"
                or p.parent not in dirs
                or p.suffix.lower() != ".jpg"
                or args[1] != "r"
            ):
                raise PermissionError(p)

    sys.addaudithook(guard)
    predicted = set()
    for i, group in enumerate(windows):
        for j, path in enumerate(group):
            with Image.open(path) as image:
                hits = detector.match(image.convert("RGB"), str(path))
            if hits:
                print(json.dumps(dict(window=i, frame=j, path=str(path), hits=hits)))
                predicted.update((i, j, h["direction"]) for h in hits)
    result = dict(
        version=VERSION,
        digest=detector.digest,
        frames=len(seen),
        predictions=len(predicted),
    )
    if args.truth:
        truth = set()
        for i, a, b, side in json.loads(Path(args.truth).read_text()):
            if not (
                0 <= i < len(windows)
                and 0 <= a <= b < len(windows[i])
                and side in ("left", "right")
            ):
                raise ValueError("Invalid truth interval")
            truth.update((i, j, side) for j in range(a, b + 1))
        result.update(metrics(truth, predicted))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
