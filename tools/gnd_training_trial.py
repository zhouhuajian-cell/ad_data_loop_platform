"""Isolated ablation: replay real training images and supervise only synthetic paint.
Never modifies the deployed weights or marks a preview eligible for delivery.
"""

from pathlib import Path
import json
import cv2
import numpy as np
import torch
from lane_multitask import network, LABELS, input_tensor
from gnd_layout_qc import supervision
from validate_lane_raw import paired_packages, package_key
from train_lane_multitask import pack


def synthetic(folder, exclude):
    def read(name):
        return json.loads((folder / name).read_text())

    cfg = read("config.json")
    graph = read("layout.json")
    report = read("layout_qc.json")
    if (
        package_key(cfg["source"]) in exclude
        or not report["geometry_checks_passed"]
        or report["issues"]
    ):
        raise ValueError("ineligible experiment")
    for ann in sorted((folder / "annotations").glob("*.json")):
        row = json.loads(ann.read_text())
        mask = cv2.imread(
            str(folder / "instances" / (ann.stem + ".png")), cv2.IMREAD_UNCHANGED
        )
        if mask is None or row["synthetic_pixels"] != np.count_nonzero(mask):
            raise ValueError(ann)
        y, w = supervision(graph, row["layout"], mask)
        if not w.any():
            continue
        image = cv2.imread(str(folder / (ann.stem + "_gnd.jpg")))
        if image.shape[:2] != mask.shape:
            raise ValueError("invalid shape")
        yield input_tensor(image), y, w


def train(base, hold, manifest, out, mode="replay"):
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.manual_seed(47)
    exclude = {package_key(p) for p in json.load(open(hold))}
    if paired_packages(base + ".jsonl") & exclude:
        raise ValueError("training overlap")
    renders = [Path(p) for p in json.load(open(manifest))]
    samples = [row for d in renders for row in synthetic(d, exclude)]
    if not samples:
        raise ValueError("no mapped synthetic instances")
    print("synthetic", len(samples), flush=True)
    # Keep the same real minibatches, initial weights and optimizer in both arms.
    roots = sorted({Path(json.loads(s)).parent.parent for s in open(base + ".jsonl")})
    real = [(x, y) for p in roots[::7] for x, y, _ in pack(p, uniform=12)]
    if len(real) < 48:
        raise ValueError("too few real frames")
    print("real", len(real), flush=True)
    state = torch.load(base, map_location="cpu", weights_only=True)
    if tuple(state["labels"]) != LABELS:
        raise ValueError("label order mismatch")
    if mode not in ("replay", "anchored"):
        raise ValueError("invalid trial mode")
    if mode == "anchored":
        teacher = network()
        teacher.load_state_dict(state["net"])
        teacher.eval().requires_grad_(False)
        weights = torch.tensor([5, 6, 12, 14, 4, 8, 10, 8, 10, 10, 6]).view(1, -1, 1, 1)
    for arm in ("real", "mixed"):
        net = network()
        net.load_state_dict(state["net"])
        net.eval()
        for p in net[:5].parameters():
            p.requires_grad_(False)
        opt = torch.optim.AdamW(net.parameters(), lr=0.00008)
        rng = np.random.default_rng(47)
        for epoch in range(3):
            order = rng.permutation(len(real))
            for j in range(0, len(order), 12):
                x, y = [
                    torch.tensor(np.stack(v), dtype=torch.float32)
                    for v in zip(*(real[i] for i in order[j : j + 12]))
                ]
                logits = net(x)
                bce = torch.nn.functional.binary_cross_entropy_with_logits
                if mode == "anchored":
                    # Preserve the base model's rare point responses on real frames.
                    err = bce(logits, y, pos_weight=weights, reduction="none")
                    loss = (err * (0.1 + (logits.sigmoid() - y).square())).mean()
                    loss = loss + 0.15 * torch.nn.functional.smooth_l1_loss(
                        logits, teacher(x)
                    )
                else:
                    loss = bce(logits, y)
                ids = rng.integers(len(samples), size=3)
                if arm == "mixed":
                    u, v, w = [
                        torch.tensor(np.stack(a), dtype=torch.float32)
                        for a in zip(*(samples[i] for i in ids))
                    ]
                    extra = torch.nn.functional.binary_cross_entropy_with_logits(
                        net(u), v, reduction="none"
                    )
                    scale = 0.005 if mode == "anchored" else 0.025
                    loss = loss + scale * (extra * w).sum() / w.sum().clamp(min=1)
                opt.zero_grad()
                loss.backward()
                opt.step()
        dest = out + "_" + arm + ".pt"
        with open(dest, "xb") as f:
            torch.save(
                dict(
                    labels=LABELS,
                    net=net.state_dict(),
                    experimental=True,
                    trial=mode,
                    arm=arm,
                ),
                f,
            )
        Path(dest + ".jsonl").write_bytes(Path(base + ".jsonl").read_bytes())
        print(dest, flush=True)


if __name__ == "__main__":
    import sys

    train(*sys.argv[1:])
