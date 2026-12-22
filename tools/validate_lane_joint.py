"""Read originals once, log per-frame outputs, then score in a separate process."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, json
import cv2, numpy as np
from benchmark_lane_heads import components, release_metrics
from lane_multitask import LABELS, network, predict
from validate_lane_raw import package_key, paired_packages


def evaluate(packs, models, out):
    import torch

    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    nets = []
    excluded = set()
    for name in models:
        excluded.update(paired_packages(name + ".jsonl"))
        state = torch.load(name, map_location="cpu", weights_only=True)
        if tuple(state["labels"]) != LABELS:
            raise ValueError(name)
        n = network()
        n.load_state_dict(state["net"])
        nets.append(n.eval())
    if not nets or not packs or len(set(models)) != len(models):
        raise ValueError("unique models and nonempty validation required")
    frames = []
    for p in packs:
        root = Path(p) / "img_ori"
        if (
            package_key(p) in excluded
            or not root.is_absolute()
            or root.resolve() != root
        ):
            raise ValueError(p)
        excluded.add(package_key(p))
        files = sorted(
            f for f in root.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")
        )
        if not files or any(f.is_symlink() or not f.is_file() for f in files):
            raise ValueError(p)
        frames.extend(files)

    def decode(p):
        raw = p.read_bytes()
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            raise ValueError(p)
        return im, hashlib.sha256(raw).hexdigest()

    print("planned", len(frames), flush=True)
    with ThreadPoolExecutor(3) as pool, open(out, "x") as log, open(
        out + ".sha", "x"
    ) as hashes:
        for j in range(0, len(frames), 4):
            paths = frames[j : j + 4]
            ims, sha = zip(*pool.map(decode, paths))
            result = [predict(n, ims) for n in nets]
            for path, im, digest, *heat in zip(paths, ims, sha, *result):
                print(
                    json.dumps(
                        [str(path), im.shape[:2], *[list(components(x)) for x in heat]]
                    ),
                    file=log,
                )
                print(digest, file=hashes)
            if j % 200 == 0:
                log.flush()
                hashes.flush()
                print("completed", j + len(paths), flush=True)
    Path(out + ".sealed").write_text(
        json.dumps(
            dict(
                frames=len(frames),
                models={
                    m: hashlib.sha256(Path(m).read_bytes()).hexdigest() for m in models
                },
                digest=hashlib.sha256(Path(out).read_bytes()).hexdigest(),
                hashes=hashlib.sha256(Path(out + ".sha").read_bytes()).hexdigest(),
            )
        )
    )


def check(out):
    seal = json.loads(Path(out + ".sealed").read_text())
    if seal["digest"] != hashlib.sha256(Path(out).read_bytes()).hexdigest():
        raise ValueError("prediction digest")
    if seal["hashes"] != hashlib.sha256(Path(out + ".sha").read_bytes()).hexdigest():
        raise ValueError("source manifest digest")
    if len(Path(out + ".sha").read_text().splitlines()) != seal["frames"]:
        raise ValueError("missing frames")
    return seal


def score_styles(out):
    seal = check(out)
    totals = np.zeros((len(seal["models"]), 2, 3), int)
    valid = 0
    for path, shape, *runs in map(json.loads, open(out)):
        p = Path(path)
        m = p.parent.parent / "seg_lane" / (p.stem + ".png")
        if not m.is_file():
            continue
        mask = cv2.imread(str(m))
        if mask is None or list(mask.shape[:2]) != shape:
            continue
        valid += 1
        b, g, r = cv2.split(mask[int(shape[0] * 0.4) : int(shape[0] * 0.9)])
        for k, truth in enumerate(
            [(g > 220) & (r < 45) & (b < 60), (r > 210) & (b > 200) & (g < 65)]
        ):
            ref = (
                cv2.resize(
                    truth.astype(np.float32), (128, 36), interpolation=cv2.INTER_AREA
                )
                > 0.13
            )
            for i, hits in enumerate(runs):
                proposals = [z for z in hits if z[0] in (k, k + 2)]
                matched = any(
                    ref[max(0, y - 2) : y + h + 2, max(0, x - 2) : x + w + 2].any()
                    for _, x, y, w, h, _ in proposals
                )
                totals[i, k] += [
                    int(matched),
                    int(bool(proposals) and not matched),
                    int(ref.any() and not matched),
                ]
    names = ["solid_any_color", "dash_any_color"]
    reports = [
        {k: v for k, v in release_metrics(dict(zip(names, row))).items() if k in names}
        for row in totals
    ]
    Path(out + ".metrics.json").write_text(
        json.dumps(dict(scoreable=valid, reports=reports, formal_validation=False))
    )
    print("style", valid, totals.tolist(), flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["infer", "styles", "survey"])
    parser.add_argument("output")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--models", nargs="+")
    args = parser.parse_args()
    if args.operation == "infer":
        if not args.manifest or not args.models:
            parser.error("missing manifest or models")
        evaluate(
            json.loads(args.manifest.read_text(encoding="utf-8-sig")),
            args.models,
            args.output,
        )
    elif args.operation == "styles":
        score_styles(args.output)
    else:
        from benchmark_lane_heads import score

        check(args.output)
        score(args.output)
