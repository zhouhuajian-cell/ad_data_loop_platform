"""Offline only. Arguments: JSON array of {images: img_ori path, window_start: zero-based index}, new model folder."""

import torch, random, json, sys
from lane_net import preprocess, model
from pathlib import Path
import cv2, numpy as np


def main():
    cv2.setNumThreads(1)
    final = sys.argv[3:] == ["--final"]
    torch.set_num_threads(2 if final else 3)
    torch.manual_seed(17)
    random.seed(17)
    with open(sys.argv[1], encoding="utf8") as manifest:
        packages = json.load(manifest)
    if len(packages) < 2:
        raise ValueError("Need at least two independent drives")
    files = [sorted(Path(row["images"]).resolve().glob("*.jpg")) for row in packages]
    if any(not ps for ps in files) or len({ps[0].parent for ps in files}) != len(files):
        raise ValueError("Empty or repeated source folder")
    output = Path(sys.argv[2]).resolve()
    if any(ps[0].parent.parent in [output, *output.parents] for ps in files):
        raise ValueError("Use a separate model directory")
    output.mkdir(parents=True, exist_ok=False)

    def read(p):
        from pathlib import Path

        a = cv2.imread(str(p), cv2.IMREAD_REDUCED_GRAYSCALE_2)
        m = cv2.imread(
            str(Path(p).parent.parent / "seg_lane" / (Path(p).stem + ".png")),
            cv2.IMREAD_REDUCED_COLOR_2,
        )
        b, g, r = cv2.split(m)
        y = np.stack(
            [(g > 220) & (r < 45), (r > 210) & (b > 200) & (g < 65)], axis=2
        ).astype(np.float32)
        y = cv2.resize(
            y[int(0.4 * len(y)) : int(0.9 * len(y))],
            (128, 36),
            interpolation=cv2.INTER_AREA,
        )
        return preprocess(a), np.where(y.max(axis=2) > 0.13, y.argmax(axis=2) + 1, 0)

    frames = []
    for i, ps in enumerate(files):
        start = int(packages[i]["window_start"])
        ids = sorted(
            set(range(0, len(ps), 9))
            | set(range(max(0, start - 6), min(len(ps), start + 33), 2))
        )
        for k in ids:
            x, y = read(ps[k])
            frames.append((i, k, x, y, start - 3 <= k <= start + 27))
        print("loaded", i, len(frames))
    X = torch.tensor(np.stack([r[2] for r in frames]))
    Y = torch.tensor(np.stack([r[3] for r in frames]))
    if final:
        X = X.contiguous(memory_format=torch.channels_last)
    for hold in ([-1] if final else [len(files) - 1, *range(len(files) - 1)]):
        idx = [
            j
            for j, (i, k, x, y, target) in enumerate(frames)
            if i != hold
            for _ in range(3 if target else 1)
        ]
        test = [j for j, (i, k, x, y, target) in enumerate(frames) if i == hold]
        net = model()
        if final:
            net.to(memory_format=torch.channels_last)
        opt = torch.optim.AdamW(net.parameters(), lr=0.003)
        loss = torch.nn.CrossEntropyLoss(weight=torch.tensor([1.0, 5.0, 11.0]))
        for epoch in range(16 if final else 12):
            net.train()
            random.shuffle(idx)
            for n in range(0, len(idx), 16):
                ix = idx[n : n + 16]
                x = X[ix]
                y = Y[ix]
                if random.random() < 0.5:
                    x = x.flip(3)
                    y = y.flip(2)
                x = x * random.uniform(0.75, 1.25)
                x[:, 0] += random.uniform(-0.35, 0.35)
                opt.zero_grad()
                v = loss(net(x), y)
                v.backward()
                opt.step()
            if final and epoch == 15:
                torch.save(net.state_dict(), output / "final15.pt")
            if not final and epoch in [3, 7, 11]:
                net.eval()
                with torch.no_grad():
                    z = torch.cat(
                        [net(X[t]).argmax(1) for t in torch.tensor(test).split(16)]
                    )
                    t = Y[test]
                    print(
                        hold,
                        epoch,
                        [
                            round(
                                float(
                                    ((z == c) & (t == c)).sum()
                                    / ((z == c) | (t == c)).sum()
                                ),
                                3,
                            )
                            for c in (1, 2)
                        ],
                    )
                    torch.save(net.state_dict(), output / f"hold{hold}.pt")


if __name__ == "__main__":
    main()
