"""Fine-tune survey heads across routes, balancing rare labels with ordinary driving."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import torch
from torch.nn import functional as F
import numpy as np, cv2, json
from train_lane_multitask import pack
from lane_multitask import network, LABELS
from validate_lane_raw import paired_packages, package_key


def fit(base, hold, out):
    if Path(out).exists():
        raise ValueError("existing output")
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    torch.manual_seed(53)
    if paired_packages(base + ".jsonl") & set(map(package_key, hold)):
        raise ValueError("validation overlap")
    frames = {json.loads(s) for s in open(base + ".jsonl")}
    roots = sorted({Path(p).parent.parent for p in frames})
    data = []
    with ThreadPoolExecutor(2) as pool, open(out + ".jsonl", "x") as log:
        for p in sorted(frames):
            print(json.dumps(p), file=log)
        for i, batch in enumerate(pool.map(lambda p: pack(p, uniform=29), roots)):
            for x, y, path in batch:
                data.append((x, y))
                if path not in frames:
                    frames.add(path)
                    print(json.dumps(path), file=log)
            if i % 10 == 0:
                print(i, len(data), flush=True)
    if len(data) < 1000:
        raise ValueError("insufficient projected frames")
    active = np.stack([y.max((1, 2)) for x, y in data])
    count = active.sum(0)
    print("positives", dict(zip(LABELS, count.tolist())), flush=True)
    # Limit oversampling when only a few scenes are available.
    importance = np.maximum(
        1, (active * np.sqrt(len(data) / count.clip(1))).max(1)
    ).clip(1, 4)
    weights = torch.tensor(importance)
    torch.cuda.set_per_process_memory_fraction(0.13)
    net = network()
    state = torch.load(base, map_location="cpu", weights_only=True)
    if tuple(state["labels"]) != LABELS:
        raise ValueError("wrong labels")
    net.load_state_dict(state["net"])
    net.cuda().train()
    optim = torch.optim.AdamW(net.parameters(), lr=0.00038)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optim, 14, eta_min=0.00005)
    pos = torch.tensor([4, 6, 10, 15, 5, 7, 7, 6, 10, 10, 8], device="cuda").view(
        1, -1, 1, 1
    )
    for epoch in range(14):
        # Every frame is seen every epoch, plus a bounded rare-class replay.
        idx = torch.cat(
            [torch.arange(len(data)), torch.multinomial(weights, len(data) // 3, True)]
        )
        losses = []
        for js in idx[torch.randperm(len(idx))].split(20):
            xs, ys = map(np.stack, zip(*(data[j] for j in js.tolist())))
            x = torch.tensor(xs, device="cuda", dtype=torch.float32)
            y = torch.tensor(ys, device="cuda", dtype=torch.float32)
            if torch.rand(1).item() < 0.5:
                x, y = x.flip(3), y.flip(3)
            light = torch.empty_like(x[:, :1, :1, :1]).uniform_(0.62, 1.23)
            x[:, 0:1] = (x[:, 0:1] + 1.44) * light - 1.44
            x[:, 1:] *= light
            logits = net(x)
            prob = logits.sigmoid()
            bce = F.binary_cross_entropy_with_logits(
                logits, y, pos_weight=pos, reduction="none"
            )
            focus = (prob - y).square() + 0.15
            dice = 1 - (2 * (prob * y).sum((0, 2, 3)) + 1) / (
                (prob + y).sum((0, 2, 3)) + 1
            )
            loss = (bce * focus).mean() + 0.025 * dice.mean()
            optim.zero_grad()
            loss.backward()
            optim.step()
            losses.append(loss.detach())
        print(epoch, float(torch.stack(losses).mean()), flush=True)
        schedule.step()
    torch.save(dict(net=net.cpu().state_dict(), labels=LABELS), out)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    for name in ("base", "hold", "out"):
        parser.add_argument(name)
    args = parser.parse_args()
    fit(
        args.base, json.loads(Path(args.hold).read_text(encoding="utf-8-sig")), args.out
    )
