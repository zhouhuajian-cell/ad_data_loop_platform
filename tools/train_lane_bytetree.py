"""Fine-tune the lane model on matching Bytetree img_ori and seg_raw frames."""

from pathlib import Path
import cv2, numpy as np, json, os
import random, hashlib, torch
import argparse
from lane_net import preprocess, model
from concurrent.futures import ThreadPoolExecutor
from itertools import islice


def read(p):
    rows = []
    with os.scandir(p / "seg_raw") as it:
        files = [f.name for f in islice(it, 700) if f.name.endswith(".png")]
    if not files:
        return rows
    for i in np.unique(np.linspace(0, len(files) - 1, 10, dtype=int)):
        f = files[i]
        try:
            path = p / "img_ori" / (f[:-4] + ".jpg")
            im = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), 0)
            m = cv2.imdecode(
                np.frombuffer((p / "seg_raw" / f).read_bytes(), np.uint8), 1
            )
            if im is None or m is None or im.shape != m.shape[:2]:
                continue
            m = m[int(0.4 * len(m)) : int(0.9 * len(m))]
            z = np.stack(
                [
                    cv2.resize(
                        cv2.inRange(m, c, c), (128, 36), interpolation=cv2.INTER_AREA
                    )
                    for c in [
                        (0, 255, 0),
                        (232, 35, 244),
                        (153, 153, 190),
                        (0, 128, 255),
                    ]
                ]
            )
            y = np.where(z.max(0) > 30, z.argmax(0) + 1, 0)
            if np.count_nonzero(y) > 10:
                rows.append(
                    (preprocess(im).astype(np.float16), y.astype(np.uint8), str(path))
                )
        except OSError:
            continue
    return rows


def main():
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    torch.manual_seed(94)
    rng = random.Random(94)
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("manifest", help="JSONL of absolute Bytetree pack paths")
    args.add_argument("initial")
    args.add_argument("output")
    args.add_argument("--bundle", type=Path, help="Optional dual-model checkpoint")
    args.add_argument("--holdout", nargs="+", default=["20231024", "20230608"])
    options = args.parse_args()
    packs = sorted(
        set(
            Path(json.loads(l)) for l in Path(options.manifest).read_text().splitlines()
        )
    )
    jobs = [p for p in packs if p.parent.name not in options.holdout]
    frames = []
    out = options.output
    if Path(out).exists() or (options.bundle and options.bundle.exists()):
        raise FileExistsError(out)
    with ThreadPoolExecutor(6) as ex, open(out + ".jsonl", "x") as log:
        for n, items in enumerate(ex.map(read, jobs)):
            for x, y, path in items:
                frames.append((x, y))
                print(json.dumps(path), file=log)
            if n % 5 == 0:
                print(n, len(frames))
                log.flush()
    print("loaded", len(frames))
    if len(frames) <= 300:
        raise RuntimeError("Too few pairs")
    net = model(4)
    net.load_state_dict(
        torch.load(options.initial, map_location="cpu", weights_only=True)
    )
    head = torch.nn.Conv2d(24, 5, 1)
    with torch.no_grad():
        head.weight[:4].copy_(net[-1].weight)
        head.bias[:4].copy_(net[-1].bias)
        head.weight[4].copy_(net[-1].weight[1])
        head.bias[4].copy_(net[-1].bias[1] - 0.8)
    net[-1] = head
    net.to(memory_format=torch.channels_last)
    opt = torch.optim.AdamW(net.parameters(), lr=0.00035)
    criterion = torch.nn.CrossEntropyLoss(
        weight=torch.tensor([1.0, 2.0, 4.0, 3.0, 3.0], device="cpu")
    )
    for epoch in range(10):
        rng.shuffle(frames)
        loss = []
        for n in range(0, len(frames), 48):
            xx = []
            yy = []
            for x, y in frames[n : n + 48]:
                j = rng.randrange(65)
                k = rng.randrange(9)
                x = x[:, k * 4 : k * 4 + 112, j * 4 : j * 4 + 256]
                y = y[k : k + 28, j : j + 64]
                if rng.random() < 0.5:
                    x, y = x[:, :, ::-1], y[:, ::-1]
                xx.append(x)
                yy.append(y)
            a = torch.tensor(
                np.stack(xx), device="cpu", dtype=torch.float32
            ).contiguous(memory_format=torch.channels_last)
            b = torch.tensor(np.stack(yy), device="cpu", dtype=torch.long)
            a *= rng.uniform(0.65, 1.28)
            a[:, 0] += rng.uniform(-0.32, 0.32)
            opt.zero_grad()
            v = criterion(net(a), b)
            v.backward()
            opt.step()
            loss.append(v.item())
        print("epoch", epoch, np.mean(loss), flush=True)
    torch.save(net.cpu().state_dict(), out)
    print(hashlib.sha256(Path(out).read_bytes()).hexdigest())
    if options.bundle:
        weights = torch.load(options.initial, map_location="cpu", weights_only=True)
        with options.bundle.open("xb") as stream:
            torch.save({"lanes": weights, "bytetree": net.state_dict()}, stream)
        print(hashlib.sha256(options.bundle.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
