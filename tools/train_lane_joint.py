"""Joint fine-tuning on surveyed road paint and partial RGB segmentation labels."""

from pathlib import Path
import json, random
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np, torch
from lane_multitask import LABELS, input_tensor, network
from train_lane_multitask import pack
from validate_lane_raw import package_key, paired_packages


def partial(p):
    files = sorted((p / "img_ori").glob("*.jpg"))
    if not files:
        return []
    batch = []
    for j in np.linspace(0, len(files) - 1, min(6, len(files) + 2), dtype=int)[1:-1]:
        path = files[j]
        mask = p / "seg_lane" / (path.stem + ".png")
        if not mask.is_file():
            continue
        m = cv2.imread(str(mask))
        if m is None:
            continue
        b, g, r = cv2.split(m[int(0.4 * len(m)) : int(0.9 * len(m))])
        styles = np.stack(
            [(g > 220) & (r < 45) & (b < 60), (r > 210) & (b > 200) & (g < 65)], axis=2
        )
        y = (
            cv2.resize(
                styles.astype(np.float32), (128, 36), interpolation=cv2.INTER_AREA
            )
            > 0.13
        )
        if y.sum() < 20:
            continue
        im = cv2.imread(str(path))
        if im is None or im.shape != m.shape:
            continue
        batch.append(
            (input_tensor(im).astype(np.float16), y.transpose(2, 0, 1), str(path))
        )
    return batch


def fit(base, bt, mx, hold, out):
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    torch.manual_seed(51)
    blocked = set(map(package_key, hold))
    if not bt or not mx or not blocked:
        raise ValueError("both training sources and holdout required")
    if blocked & (paired_packages(base + ".jsonl") | set(map(package_key, bt + mx))):
        raise ValueError("training overlap")
    net = network()
    state = torch.load(base, map_location="cpu", weights_only=True)
    if tuple(state["labels"]) != LABELS:
        raise ValueError("labels")
    net.load_state_dict(state["net"])
    torch.cuda.set_per_process_memory_fraction(0.13)
    net.cuda().train()
    opt = torch.optim.AdamW(net.parameters(), lr=0.00035)
    weights = torch.tensor([5, 6, 12, 14, 5, 8, 10, 8, 18, 18, 12], device="cuda").view(
        1, -1, 1, 1
    )
    rng = random.Random(51)
    rng.shuffle(bt)
    rng.shuffle(mx)
    seen = set()
    with ThreadPoolExecutor(3) as pool, open(out + ".jsonl", "x") as log:
        for row in open(base + ".jsonl"):
            seen.add(json.loads(row))
            log.write(row)
        for i in range(0, len(bt), 12):
            data = []
            aux = []
            for dest, fn, paths in [
                (data, lambda p: pack(p, uniform=52), bt[i : i + 12]),
                (
                    aux,
                    partial,
                    mx[
                        i
                        * len(mx)
                        // len(bt) : min(len(bt), i + 12)
                        * len(mx)
                        // len(bt)
                    ],
                ),
            ]:
                for batch in pool.map(fn, map(Path, paths)):
                    for x, y, path in batch:
                        dest.append((x, y))
                        if path not in seen:
                            print(json.dumps(path), file=log)
                            seen.add(path)
                log.flush()
            print("chunk", i, len(data), len(aux), "unique", len(seen), flush=True)
            if not data:
                raise ValueError("empty supervised training batch")
            for epoch in range(5):
                rng.shuffle(data)
                rng.shuffle(aux)
                for j in range(0, max(len(data), len(aux) * 4), 16):
                    full = data[j : j + 16] or data[:16]
                    group = full + aux[j // 4 : j // 4 + 4]
                    a = torch.tensor(
                        np.stack([r[0] for r in group]),
                        device="cuda",
                        dtype=torch.float32,
                    )
                    target = torch.tensor(
                        np.stack([r[1] for r in full]),
                        device="cuda",
                        dtype=torch.float32,
                    )
                    flip = rng.random() < 0.5
                    if flip:
                        a = a.flip(3)
                    a[:, 0:1] *= torch.empty_like(a[:, :1, :1, :1]).uniform_(0.65, 1.15)
                    z = net(a)
                    if flip:
                        z = z.flip(3)
                    main = z[: len(full)]
                    bce = torch.nn.functional.binary_cross_entropy_with_logits(
                        main, target, pos_weight=weights, reduction="none"
                    )
                    loss = (bce * (0.12 + (main.sigmoid() - target).square())).mean()
                    if len(group) > len(full):
                        styles = torch.tensor(
                            np.stack([r[1] for r in group[len(full) :]]), device="cuda"
                        )
                        # Only supervise observed style. No color, junction or background pseudo-labels.
                        union = z[len(full) :, :4].reshape(-1, 2, 2, 36, 128).amax(1)
                        loss = (
                            loss
                            + 0.002
                            * torch.nn.functional.softplus(-union[styles]).mean()
                        )
                    opt.zero_grad()
                    loss.backward()
                    opt.step()
            print("loss", float(loss), flush=True)
    torch.save(dict(net=net.cpu().state_dict(), labels=LABELS), out)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    for name in ("base", "bt", "mx", "hold", "out"):
        parser.add_argument(name)
    args = parser.parse_args()
    if Path(args.out).exists():
        parser.error("model output already exists")
    fit(
        args.base,
        *(
            json.loads(Path(p).read_text(encoding="utf-8-sig"))
            for p in (args.bt, args.mx, args.hold)
        ),
        args.out
    )
