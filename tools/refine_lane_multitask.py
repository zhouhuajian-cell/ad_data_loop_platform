"""Refine road-paint heads only on explicitly allowed training packages."""

import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import torch
from lane_multitask import LABELS, network
from train_lane_multitask import pack
from validate_lane_raw import package_key


def fit(base, hold, out):
    torch.manual_seed(46)
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    roots = sorted({Path(json.loads(s)).parent.parent for s in open(base + ".jsonl")})
    excluded = {package_key(p) for p in json.load(open(hold))}
    if any(package_key(p) in excluded for p in roots):
        raise ValueError("Overlapping validation packs")
    data = []
    with ThreadPoolExecutor(3) as pool, open(out + ".jsonl", "x") as log:
        for batch in pool.map(lambda p: pack(p, uniform=36), roots):
            for x, y, path in batch:
                data.append((x, y))
                print(json.dumps(path), file=log)
            log.flush()
            print("frames", len(data), flush=True)
    assert len(data) > 1000
    x, y = map(np.stack, zip(*data))
    del data
    torch.cuda.set_per_process_memory_fraction(0.14)
    state = torch.load(base, map_location="cpu", weights_only=True)
    assert tuple(state["labels"]) == LABELS
    net = network()
    net.load_state_dict(state["net"])
    net.cuda().train()
    counts = y.max((2, 3)).sum(0)
    print("positives", counts.tolist(), flush=True)
    optim = torch.optim.AdamW(net.parameters(), lr=0.0006)
    weights = torch.tensor([5, 6, 12, 14, 4, 8, 10, 8, 10, 10, 6], device="cuda").view(
        1, -1, 1, 1
    )
    for epoch in range(18):
        losses = []
        for idx in torch.randperm(len(x)).split(24):
            a = torch.as_tensor(x[idx.numpy()], device="cuda", dtype=torch.float32)
            b = torch.as_tensor(y[idx.numpy()], device="cuda", dtype=torch.float32)
            if torch.rand(1).item() < 0.5:
                a, b = a.flip(3), b.flip(3)
            a[:, 0:1] *= torch.empty_like(a[:, :1, :1, :1]).uniform_(0.65, 1.15)
            a[:, 2:] *= torch.empty_like(a[:, :1, :1, :1]).uniform_(0.65, 1.3)
            logits = net(a)
            err = torch.nn.functional.binary_cross_entropy_with_logits(
                logits, b, pos_weight=weights, reduction="none"
            )
            loss = (err * (0.1 + (logits.sigmoid() - b).square())).mean()
            optim.zero_grad()
            loss.backward()
            optim.step()
            losses.append(loss.detach())
        print(epoch, torch.stack(losses).mean().item(), flush=True)
    torch.save(dict(net=net.cpu().state_dict(), labels=LABELS), out)


if __name__ == "__main__":
    import sys

    fit(*sys.argv[1:])
