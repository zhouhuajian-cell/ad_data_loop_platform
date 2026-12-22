"""Train on read-only 05_maxieye data. Arguments: pool.json baseline_packs.json initial.pt output.pt."""

import sys, json, random, hashlib
from pathlib import Path
import cv2, numpy as np, torch
from lane_net import model, preprocess
from concurrent.futures import ThreadPoolExecutor


def read(row):
    p, k = row
    files = sorted((p / "seg_lane").glob("*.png"))
    if not files:
        return []
    data = []
    for i in np.unique(np.linspace(len(files) * 0.08, len(files) * 0.92, k, dtype=int)):
        mask = files[min(i, len(files) - 1)]
        path = p / "img_ori" / (mask.stem + ".jpg")
        if not path.is_file():
            continue
        im = cv2.imread(str(path), cv2.IMREAD_REDUCED_GRAYSCALE_2)
        m = cv2.imread(str(mask))
        if (
            im is None
            or m is None
            or abs(im.shape[1] / im.shape[0] - m.shape[1] / m.shape[0]) > 0.01
        ):
            continue
        m = m[int(0.4 * len(m)) : int(0.9 * len(m))]
        z = np.stack(
            [
                cv2.resize(
                    cv2.inRange(m, c, c), (128, 36), interpolation=cv2.INTER_AREA
                )
                for c in [(0, 255, 0), (232, 35, 244), (153, 153, 190)]
            ]
        )
        y = np.where(z.max(0) > 30, z.argmax(0) + 1, 0)
        if np.count_nonzero(y) >= 8:
            data.append(
                (preprocess(im).astype(np.float16), y.astype(np.uint8), str(path))
            )
    return data


def train(root, old, initial, out, *, expand=False):
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.manual_seed(71)
    rng = random.Random(71)
    base = set(json.loads(Path(old).read_text()))
    packs = list(map(Path, json.loads(Path(root).read_text())))
    if Path(out).exists():
        raise FileExistsError(out)
    jobs = [] if expand else [(Path(p), 6) for p in sorted(base)]
    sample = (
        [("02_HS5-001", 760), ("05_MG6_002", 760)]
        if expand
        else [("02_HS5-001", 320), ("05_MG6_002", 320), ("03_FT-001", 7)]
    )
    for car, count in sample:
        sub = [p for p in packs if p.parts[-3] == car and str(p) not in base]
        jobs.extend(
            (p, 3 if expand else 5) for p in rng.sample(sub, min(count, len(sub)))
        )
    if any(1796688000 <= float(p.name) < 1796860800 for p, k in jobs):
        raise ValueError("December 8/9 validation leakage")
    frames = []
    with ThreadPoolExecutor(3) as pool, open(out + ".jsonl", "x") as log:
        for n, items in enumerate(pool.map(read, jobs)):
            for x, y, path in items:
                frames.append((x, y))
                print(json.dumps(path), file=log)
            if n % 25 == 0:
                print(n, len(frames), flush=True)
                log.flush()
    used = {
        str(Path(json.loads(line)).parent.parent)
        for line in Path(out + ".jsonl").read_text().splitlines()
    }
    Path(out + ".packs.json").write_text(json.dumps(sorted(base | used)))
    print("loaded", len(frames))
    if len(frames) <= 1200 or not torch.cuda.is_available():
        raise RuntimeError("requires >1200 pairs and CUDA")
    torch.cuda.set_per_process_memory_fraction(0.30)
    net = model(4 if expand else 3)
    net.load_state_dict(torch.load(initial, weights_only=True, map_location="cpu"))
    if not expand:
        head = torch.nn.Conv2d(24, 4, 1)
        with torch.no_grad():
            head.weight[:3].copy_(net[-1].weight)
            head.bias[:3].copy_(net[-1].bias)
        net[-1] = head
    net.cuda().to(memory_format=torch.channels_last)
    opt = torch.optim.AdamW(net.parameters(), lr=0.00035 if expand else 0.00065)
    criterion = torch.nn.CrossEntropyLoss(
        weight=torch.tensor(
            [1.0, 2.0, 4.0, 3.0] if expand else [1.0, 4.0, 8.0, 6.0], device="cuda"
        )
    )
    for epoch in range(14):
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
                np.stack(xx), device="cuda", dtype=torch.float32
            ).contiguous(memory_format=torch.channels_last)
            b = torch.tensor(np.stack(yy), device="cuda", dtype=torch.long)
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


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("root", "old", "initial", "out"):
        parser.add_argument(field)
    parser.add_argument(
        "--expand",
        action="store_true",
        help="Fine-tune a four-class checkpoint on new packs only",
    )
    train(**vars(parser.parse_args()))
