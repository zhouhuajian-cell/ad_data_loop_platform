"""Pixel-level comparison of raw-image-only lane style models, evaluated after inference."""

from train_lane_style import style_net, style_predict
from validate_lane_raw import package_key, paired_packages
from score_lane_styles import counts
from benchmark_lane_heads import release_metrics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import torch, numpy as np, cv2, json, hashlib


def compare(paths, models, out):
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    excluded = set()
    nets = []
    for name in models:
        excluded.update(paired_packages(name + ".jsonl"))
        nets.append(style_net(name).eval())
    files = []
    for root in paths:
        p = Path(root) / "img_ori"
        if not p.is_absolute() or p.resolve() != p or package_key(root) in excluded:
            raise ValueError(p)
        excluded.add(package_key(root))
        images = sorted(
            f for f in p.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")
        )
        if not images or any(f.is_symlink() or not f.is_file() for f in images):
            raise ValueError(p)
        files.extend(images)

    def load(p):
        raw = p.read_bytes()
        return (
            cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR),
            hashlib.sha256(raw).hexdigest(),
        )

    masks = []
    shapes = []
    with ThreadPoolExecutor(2) as pool, open(out + ".pred", "x") as log:
        for j in range(0, len(files), 4):
            ps = files[j : j + 4]
            ims, sha = zip(*pool.map(load, ps))
            preds = np.stack([style_predict(net, ims) for net in nets], axis=1)
            for p, im, h, pr in zip(ps, ims, sha, preds):
                bit = np.packbits(pr > 0.65, axis=-1)
                shapes.append(im.shape[:2])
                masks.append(bit)
                print(
                    json.dumps([str(p), h, hashlib.sha256(bit.tobytes()).hexdigest()]),
                    file=log,
                )
            if not j % 200:
                print(out, j, len(files), flush=True)
    if len(masks) != len(files):
        raise ValueError("missing predictions")
    total = np.zeros((len(nets), 2, 3), np.int64)
    valid = 0
    for i, (p, mask) in enumerate(zip(files, masks)):
        f = p.parent.parent / "seg_lane" / (p.stem + ".png")
        if not f.is_file():
            continue
        m = cv2.imread(str(f))
        if m is None or m.shape[:2] != shapes[i]:
            continue
        b, g, r = cv2.split(m[int(0.4 * len(m)) : int(0.9 * len(m))])
        y = np.stack(
            [(g > 220) & (r < 45) & (b < 60), (r > 210) & (b > 200) & (g < 65)], axis=2
        )
        truth = (
            cv2.resize(y.astype(np.float32), (128, 36), interpolation=cv2.INTER_AREA)
            > 0.13
        )
        total += counts(
            np.unpackbits(mask, axis=-1).astype(bool), truth.transpose(2, 0, 1)
        )
        valid += 1
    names = ["solid_any_color", "dash_any_color"]
    result = dict(
        models=models,
        frames=len(files),
        scoreable=valid,
        formal_validation=False,
        scoring="grid-128x36-exact",
        reports=[
            {
                n: v
                for n, v in release_metrics(dict(zip(names, row))).items()
                if n in names
            }
            for row in total
        ],
    )
    print(out, result, flush=True)
    Path(out + ".json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("hold")
    parser.add_argument("out")
    parser.add_argument("models", nargs="+")
    args = parser.parse_args()
    compare(
        json.loads(Path(args.hold).read_text(encoding="utf-8-sig")),
        args.models,
        args.out,
    )
