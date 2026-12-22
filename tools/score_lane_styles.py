"""Evaluate style masks on held-out originals. Prediction bits live in RAM only."""

from pathlib import Path
import hashlib, json
import cv2
import numpy as np
from benchmark_lane_heads import release_metrics
from lane_multitask import LABELS, network, predict
from validate_lane_raw import paired_packages, package_key


def counts(pred, truth):
    return np.stack(
        [
            (pred & truth).sum((-2, -1)),
            (pred & ~truth).sum((-2, -1)),
            (~pred & truth).sum((-2, -1)),
        ],
        axis=-1,
    )


def dense(out):
    import torch
    from concurrent.futures import ThreadPoolExecutor
    from validate_lane_joint import check

    seal = check(out)
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    excluded = set()
    nets = []
    for path, digest in seal["models"].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != digest:
            raise ValueError(path)
        excluded.update(paired_packages(path + ".jsonl"))
        n = network()
        state = torch.load(path, map_location="cpu", weights_only=True)
        if tuple(state["labels"]) != LABELS:
            raise ValueError("classes")
        n.load_state_dict(state["net"])
        nets.append(n.eval())
    frames = [Path(json.loads(row)[0]) for row in open(out)]
    hashes = Path(out + ".sha").read_text().splitlines()
    if len(frames) != len(hashes) or not frames:
        raise ValueError("frame count")

    def read(item):
        p, digest = item
        if (
            p.parent.name != "img_ori"
            or p.resolve() != p
            or package_key(p.parent.parent) in excluded
        ):
            raise ValueError(p)
        raw = p.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("changed frame")
        return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)

    bits = []
    with ThreadPoolExecutor(2) as pool:
        for j in range(0, len(frames), 4):
            ims = list(pool.map(read, zip(frames[j : j + 4], hashes[j : j + 4])))
            batch = np.stack([predict(n, ims)[:, :4] > 0.65 for n in nets], axis=1)
            bits.extend(np.packbits(batch[:, :, 0:2] | batch[:, :, 2:4], axis=-1))
            if j % 200 == 0:
                print("raw", j, flush=True)
    # No annotations have been accessed until all predictions are frozen.
    totals = np.zeros((len(nets), 2, 3), np.int64)
    scored = 0
    for path, packed in zip(frames, bits):
        p = path.parent.parent / "seg_lane" / (path.stem + ".png")
        if not p.is_file():
            continue
        m = cv2.imread(str(p))
        if m is None:
            continue
        b, g, r = cv2.split(m[int(0.4 * len(m)) : int(0.9 * len(m))])
        styles = np.stack(
            [(g > 220) & (r < 45) & (b < 60), (r > 210) & (b > 200) & (g < 65)], axis=2
        )
        truth = (
            cv2.resize(
                styles.astype(np.float32), (128, 36), interpolation=cv2.INTER_AREA
            )
            > 0.13
        )
        totals += counts(
            np.unpackbits(packed, axis=-1).astype(bool), truth.transpose(2, 0, 1)
        )
        scored += 1
    names = ["solid_any_color", "dash_any_color"]
    result = dict(
        models=list(seal["models"]),
        frames=len(frames),
        scoreable=scored,
        formal_validation=False,
        scoring="grid-128x36-exact",
        reports=[
            {
                n: v
                for n, v in release_metrics(dict(zip(names, row))).items()
                if n in names
            }
            for row in totals
        ],
    )
    print(json.dumps(result))
    Path(out + ".grid.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    import sys

    dense(sys.argv[1])
