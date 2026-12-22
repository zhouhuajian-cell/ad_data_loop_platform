"""Train weakly supervised junction heatmaps on paired Maxieye masks."""

import json, random, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np, torch
from lane_net import model, preprocess
from perception_lane_fork import mask_pairs, segments
from lane_topology import features, topology


def sample(p):
    m = cv2.imread(
        str(p.parent.parent / "seg_lane" / (p.stem + ".png")),
        cv2.IMREAD_REDUCED_COLOR_2,
    )
    if m is None:
        return
    g = cv2.imread(str(p), cv2.IMREAD_REDUCED_GRAYSCALE_2)
    if g is None:
        return
    m = cv2.resize(m, (960, 540), interpolation=cv2.INTER_NEAREST)
    y = np.zeros((2, 36, 128), np.float32)
    for side, sy, sx, sw, a, b, join, rate in mask_pairs(*segments(m[216:486])):
        if b[0][-1] - a[0][0] < 14 or not 0.18 < rate < 2.4 or b[0][-1] < 70:
            continue
        cx = int((b[1].mean() + np.interp(b[0].mean(), sy, sx)) / 15)
        cy = int(b[0].mean() / 7.5)
        cv2.ellipse(y[int(side > 0)], (cx, cy), (4, 3), 0, 0, 360, 1, -1)
    return preprocess(g), y, str(p)


def paths(row):
    frames = sorted((Path(row["root"]) / "img_ori").glob("*.jpg"))
    ids = set(row["extra"]) | set(np.linspace(0, len(frames) - 1, 6, dtype=int))
    return [frames[k] for k in sorted(ids)]


def fit(manifest, bundle, out):
    torch.manual_seed(26)
    random.seed(26)
    cv2.setNumThreads(1)
    torch.cuda.set_per_process_memory_fraction(0.24)
    state = torch.load(bundle, map_location="cpu", weights_only=True)
    main, edge = model(4), model(5)
    for net, key in [(main, "lanes"), (edge, "bytetree")]:
        net.load_state_dict(state[key])
        net.eval().cuda()
    xs = []
    ys = []
    with ThreadPoolExecutor(5) as pool, open(
        out + ".jsonl", "x"
    ) as log, torch.no_grad():
        jobs = sum(pool.map(paths, json.load(open(manifest))), [])
        for start in range(0, len(jobs), 32):
            batch = [v for v in pool.map(sample, jobs[start : start + 32]) if v]
            if not batch:
                continue
            x, y, names = zip(*batch)
            xs.append(features(torch.tensor(np.stack(x), device="cuda"), main, edge))
            ys.append(torch.tensor(np.stack(y), device="cuda"))
            for p in names:
                print(json.dumps(p), file=log)
            if start % 128 == 0:
                print(start, len(jobs), flush=True)
                log.flush()
    x, y = torch.cat(xs), torch.cat(ys)
    pos = torch.where(y.amax((1, 2, 3)) > 0)[0]
    print("frames", len(y), "positive frames", len(pos))
    assert len(pos) > 60
    head = topology().cuda()
    opt = torch.optim.AdamW(head.parameters(), lr=0.001)
    for epoch in range(20):
        order = torch.cat((torch.randperm(len(x), device="cuda"), pos.repeat(2)))
        order = order[torch.randperm(len(order))]
        losses = []
        for idx in order.split(24):
            z, t = x[idx], y[idx]
            if random.random() < 0.5:
                z, t = z.flip(3), t.flip((1, 3))
            # Simulate incomplete paint responses; transform both targets and evidence.
            if random.random() < 0.5:
                z = z * (torch.rand_like(z[:, :1]) > 0.12)
            if random.random() < 0.5:
                scale = random.uniform(0.68, 0.96)
                theta = z.new_tensor([[1 / scale, 0, 0], [0, 1 / scale, 0]]).expand(
                    len(z), 2, 3
                )
                grid = torch.nn.functional.affine_grid(
                    theta, z.shape, align_corners=False
                )
                z, t = [
                    torch.nn.functional.grid_sample(v, grid, align_corners=False)
                    for v in (z, t)
                ]
            logits = head(z)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                logits, t, pos_weight=z.new_tensor(25.0)
            )
            opt.zero_grad()
            loss.backward()
            opt.step()
            losses.append(loss.detach())
        print(epoch, float(torch.stack(losses).mean()), flush=True)
    state["topology"] = head.cpu().state_dict()
    torch.save(state, out)


if __name__ == "__main__":
    fit(*sys.argv[1:])
