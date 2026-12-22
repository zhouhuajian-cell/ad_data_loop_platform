"""Refine lane segmentation on read-only, paired source/paint samples."""

import os

os.environ["CUDA_VISIBLE_DEVICES"] = ""
import json, sys, random, hashlib, time
from pathlib import Path
import cv2, torch, numpy as np
from lane_net import preprocess, model


def main(manifest, initial, out):
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    torch.manual_seed(51)
    rng = random.Random(51)
    packs = json.loads(Path(manifest).read_text())
    assert len({Path(p["root"]).name for p in packs}) == len(packs)
    frames = []
    for i, row in enumerate(packs):
        p = Path(row["root"])
        paths = sorted((p / "img_ori").glob("*.jpg"))
        masks = set(os.listdir(p / "seg_lane"))
        sample = set(
            np.linspace(0, len(paths) - 1, row.get("uniform", 15), dtype=int)
        ) | set(row.get("extra", []))
        count = 0
        for k in sorted(sample):
            path = paths[k]
            name = path.stem + ".png"
            if name not in masks:
                continue
            im = cv2.imread(str(path), cv2.IMREAD_REDUCED_GRAYSCALE_2)
            m = cv2.imread(str(p / "seg_lane" / name), cv2.IMREAD_REDUCED_COLOR_2)
            if im is None or m is None:
                continue
            b, g, r = cv2.split(m)
            y = np.stack(
                [(g > 220) & (r < 45), (r > 210) & (b > 200) & (g < 65)], axis=2
            ).astype(np.float32)
            z = cv2.resize(
                y[int(0.4 * len(y)) : int(0.9 * len(y))],
                (128, 36),
                interpolation=cv2.INTER_AREA,
            )
            frames.append(
                (
                    preprocess(im),
                    np.where(z.max(axis=2) > 0.13, z.argmax(axis=2) + 1, 0),
                )
            )
            count += 1
        if not count:
            raise ValueError(str(p))
        print("read", i, count, len(frames), flush=True)
    net = model()
    net.load_state_dict(torch.load(initial, weights_only=True, map_location="cpu"))
    net.to(memory_format=torch.channels_last)
    opt = torch.optim.AdamW(net.parameters(), lr=float(os.getenv("LANE_LR", ".0008")))
    criterion = torch.nn.CrossEntropyLoss(weight=torch.tensor([1.0, 4.0, 8.0]))
    for epoch in range(int(os.getenv("LANE_EPOCHS", "8"))):
        rng.shuffle(frames)
        loss = 0
        for n in range(0, len(frames), 32):
            xx = []
            yy = []
            for x, y in frames[n : n + 32]:
                off = rng.randrange(65)
                x = x[:, 16:128, off * 4 : off * 4 + 256]
                y = y[4:32, off : off + 64]
                if rng.random() < 0.5:
                    x, y = x[:, :, ::-1], y[:, ::-1]
                xx.append(x)
                yy.append(y)
            x = torch.tensor(np.stack(xx)).contiguous(memory_format=torch.channels_last)
            y = torch.tensor(np.stack(yy))
            x *= rng.uniform(0.78, 1.22)
            x[:, 0] += rng.uniform(-0.25, 0.25)
            opt.zero_grad()
            v = criterion(net(x), y)
            v.backward()
            opt.step()
            loss += v.item()
        print("epoch", epoch, loss, flush=True)
    torch.save(net.state_dict(), out)
    print(hashlib.sha256(Path(out).read_bytes()).hexdigest())


if __name__ == "__main__":
    main(*sys.argv[1:])
