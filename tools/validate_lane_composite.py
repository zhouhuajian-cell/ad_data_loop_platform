"""Replay combined GND models on a complete held-out drive. No annotations read."""

from concurrent.futures import ProcessPoolExecutor
import hashlib, os, json, io
from pathlib import Path
from validate_lane_raw import paired_packages, package_key
from lane_consensus import temporal_candidates
from gnd_taxonomy import capabilities
from benchmark_lane_heads import components
from perception_gnd import RoadPaint
from lane_multitask import network, LABELS, predict
import numpy as np, cv2
from PIL import Image
import torch


def init(models):
    global detector, nets
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    detector = RoadPaint([r["name"] for r in capabilities()["items"] if r["enabled"]])
    nets = []
    for f in models:
        state = torch.load(f, map_location="cpu", weights_only=True)
        if tuple(state["labels"]) != LABELS:
            raise ValueError(f)
        net = network()
        net.load_state_dict(state["net"])
        nets.append(net.eval())
    nets.append(detector.net)


def run(batch):
    ims = []
    hashes = []
    for p in batch:
        raw = p.read_bytes()
        hashes.append(hashlib.sha256(raw).hexdigest())
        with Image.open(io.BytesIO(raw)) as src:
            ims.append(src.convert("RGB"))
    frames = [np.asarray(im)[:, :, ::-1] for im in ims]
    heats = [predict(net, frames) for net in nets]
    return [
        (
            [str(p), [im.height, im.width], *[list(components(h)) for h in maps]],
            hits,
            digest,
        )
        for p, im, hits, digest, *maps in zip(
            batch, ims, detector.match(ims), hashes, *heats
        )
    ]


def combine(raw, rows):
    for i, (pred, hits, digest) in enumerate(rows):
        result = list(hits)
        if 0 < i < len(rows) - 1:
            for h in temporal_candidates(*raw[i - 1 : i + 2]):
                if h["label"] not in (
                    "白色实线",
                    "白色虚线",
                    "黄色实线",
                    "黄色虚线",
                    "分叉点候选",
                    "汇入点候选",
                    "虚实变化点候选",
                ):
                    continue
                name = h["label"]

                def equivalent(label):
                    if name.endswith("候选"):
                        return (
                            label
                            in {
                                "分叉点候选": ["左分叉", "右分叉", "分叉点候选"],
                                "汇入点候选": ["左汇入", "右汇入", "汇入点候选"],
                                "虚实变化点候选": [
                                    "虚转实",
                                    "实转虚",
                                    "虚实变化点候选",
                                ],
                            }[name]
                        )
                    return label.startswith(name[:2]) and name[2] in label

                if not any(
                    equivalent(t["label"]) and not t.get("weak_context") for t in result
                ):
                    result.append(h)
        yield [*pred[:2], result, digest]


def replay(packs, models, out, workers=2):
    artifacts = [
        os.environ[k]
        for k in (
            "UE5_LANE_FORK_WEIGHTS",
            "UE5_GND_HEADS",
            "UE5_GND_PALETTE",
            "UE5_GND_STYLE",
        )
    ]
    if not any(r["enabled"] for r in capabilities()["items"]):
        raise ValueError("trial disabled")
    excluded = set()
    for f in models + artifacts:
        excluded.update(paired_packages(f + ".jsonl"))
    files = []
    for p in packs:
        root = Path(p) / "img_ori"
        if (
            package_key(p) in excluded
            or not root.is_absolute()
            or root.resolve() != root
        ):
            raise ValueError(p)
        excluded.add(package_key(p))
        images = sorted(
            f for f in root.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")
        )
        if not images or any(f.is_symlink() or not f.is_file() for f in images):
            raise ValueError("invalid files")
        files += images
    if not files or not models:
        raise ValueError("missing input")
    print("planned", len(files), flush=True)
    rows = []
    with ProcessPoolExecutor(
        max_workers=workers, initializer=init, initargs=(models,)
    ) as pool, open(out, "x") as f, open(out + ".sha", "x") as hashes:
        for i, group in enumerate(
            pool.map(run, [files[j : j + 4] for j in range(0, len(files), 4)])
        ):
            for row in group:
                rows.append(row)
                print(json.dumps(row[0]), file=f)
                print(row[2], file=hashes)
            if not i % 50:
                print("processed", len(rows), flush=True)
    if [row[0][0] for row in rows] != list(map(str, files)):
        raise ValueError("incomplete scan")
    with open(out + ".graph", "x") as f:
        for r in combine([row[0] for row in rows], rows):
            print(json.dumps(r), file=f)

    def sha(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    Path(out + ".sealed").write_text(
        json.dumps(
            dict(
                frames=len(rows),
                models={m: sha(m) for m in models + [os.environ["UE5_GND_HEADS"]]},
                artifacts={m: sha(m) for m in artifacts},
                digest=sha(out),
                hashes=sha(out + ".sha"),
                graph=sha(out + ".graph"),
            )
        )
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("packs")
    parser.add_argument("output")
    parser.add_argument("models", nargs="+")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    replay(
        json.loads(Path(args.packs).read_text(encoding="utf-8-sig")),
        args.models,
        args.output,
        args.workers,
    )
