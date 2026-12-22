"""Train a separate style localizer. Keep surveyed color and junction heads unchanged."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import cv2, torch, json, random
from lane_net import model, preprocess
from validate_lane_raw import paired_packages, package_key


def read_pack(root):
    p = Path(root)
    imgs = sorted((p / "img_ori").glob("*.jpg"))
    result = []
    for j in np.linspace(0, len(imgs) - 1, min(7, len(imgs)), dtype=int)[1:-1]:
        path = imgs[j]
        label = p / "seg_lane" / (path.stem + ".png")
        if not label.is_file():
            continue
        mask = cv2.imread(str(label))
        im = cv2.imread(str(path), 0)
        if mask is None or im is None or mask.shape[:2] != im.shape:
            continue
        b, g, r = cv2.split(mask[int(0.4 * len(im)) : int(0.9 * len(im))])
        targets = np.stack(
            [(g > 220) & (r < 45) & (b < 60), (r > 210) & (b > 200) & (g < 65)], axis=2
        )
        y = (
            cv2.resize(
                targets.astype(np.float32), (128, 36), interpolation=cv2.INTER_AREA
            )
            > 0.13
        )
        result.append(
            (str(path), preprocess(im).astype(np.float16), y.transpose(2, 0, 1))
        )
    return result


def style_net(base):
    state = torch.load(base, map_location="cpu", weights_only=True)["lanes"]
    net = model(state["7.weight"].shape[0])
    net.load_state_dict(state)
    return net


def style_predict(net, images):
    x = torch.from_numpy(
        np.stack([preprocess(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)) for im in images])
    )
    with torch.inference_mode():
        a, b = net(torch.cat([x, x.flip(3)])).chunk(2)
        return ((a + b.flip(3)) * 0.5).softmax(1)[:, 1:3].numpy()


def train(base, train_roots, hold, out):
    cv2.setNumThreads(1)
    torch.manual_seed(52)
    torch.set_num_threads(1)
    blocked = set(map(package_key, hold))
    if blocked & (
        set(map(package_key, train_roots)) | paired_packages(base + ".jsonl")
    ):
        raise ValueError("train/test overlap")
    torch.cuda.set_per_process_memory_fraction(0.13)
    net = style_net(base).cuda().train()
    optim = torch.optim.AdamW(net.parameters(), lr=0.0003)
    rng = random.Random(52)
    data = []
    with open(out + ".jsonl", "x") as f, ThreadPoolExecutor(2) as pool:
        f.write(Path(base + ".jsonl").read_text().rstrip() + "\n")
        for i, rows in enumerate(pool.map(read_pack, train_roots)):
            for path, x, y in rows:
                print(json.dumps(path), file=f)
                data.append((x, y))
            if i % 25 == 0:
                print(i, len(data), flush=True)
    print("loaded", len(data))
    if not data:
        raise ValueError("missing labels")
    for epoch in range(10):
        rng.shuffle(data)
        losses = []
        for j in range(0, len(data), 24):
            x, y = map(np.stack, zip(*data[j : j + 24]))
            a = torch.tensor(x, device="cuda", dtype=torch.float32)
            t = torch.tensor(y, device="cuda", dtype=torch.float32)
            if rng.random() < 0.5:
                a, t = a.flip(3), t.flip(3)
            a[:, 0] *= rng.uniform(0.75, 1.15)
            a[:, 1] *= rng.uniform(0.65, 1.2)
            z = net(a)
            p = z.softmax(1)[:, 1:3]
            dice = 1 - (2 * (p * t).sum((0, 2, 3)) + 1) / ((p + t).sum((0, 2, 3)) + 1)
            # Train only the two observed styles against all remaining classes as a union.
            bce = torch.nn.functional.binary_cross_entropy(p, t, reduction="none")
            loss = dice.mean() + 2 * (bce * (1 + 4 * t)).mean()
            optim.zero_grad()
            loss.backward()
            optim.step()
            losses.append(loss.detach())
        print(epoch, float(torch.stack(losses).mean()), flush=True)
    torch.save(dict(lanes=net.cpu().state_dict()), out)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    for name in ("base", "train", "hold", "out"):
        parser.add_argument(name)
    args = parser.parse_args()
    if Path(args.out).exists():
        parser.error("model output exists")
    train(
        args.base,
        json.loads(Path(args.train).read_text(encoding="utf-8-sig")),
        json.loads(Path(args.hold).read_text(encoding="utf-8-sig")),
        args.out,
    )
