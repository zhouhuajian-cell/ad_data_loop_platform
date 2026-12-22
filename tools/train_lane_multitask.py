"""Train on projected Bytetree annotations. Never imported during inference."""

from pathlib import Path
import sys, json
from concurrent.futures import ThreadPoolExecutor
import torch, numpy as np, cv2
from lane_geo_training import records, junctions, Camera
from lane_multitask import LABELS, input_tensor, network


def targets(p):
    cs = records(p)
    types = (
        "白色实线",
        "白色虚线",
        "黄色实线",
        "黄色虚线",
        "人行横道",
        "停止线",
        "纵向减速",
        "导流区",
    )
    rows = [
        (i, v) for _, name, v in cs for i, k in enumerate(types) if name.startswith(k)
    ]
    mapping = {"diverge": 8, "converge": 9, "trans_point": 10, "虚实变化点": 10}
    rows.extend(
        (mapping[j["kind"]], np.array([j["xyz"]]))
        for j in junctions(p, cs)
        if j["kind"] in mapping
    )
    xyz = np.concatenate([v for i, v in rows])
    t = np.concatenate([np.full(len(v), i) for i, v in rows])
    return xyz, t


def pack(p, uniform=0):
    try:
        cam = Camera(p)
        xyz, t = targets(p)
        frames = []
        poses = cam.pose[:: max(1, len(cam.pose) // 80)]
        if uniform:
            poses = cam.pose[
                np.linspace(
                    0, len(cam.pose) - 1, min(len(cam.pose), uniform), dtype=int
                )
            ]
        for pose in poses:
            ix, uv = cam.project(xyz, pose)
            if len(ix) < 60:
                continue
            if not uniform and len(frames) >= 8 and t[ix].max() < 8:
                continue
            path = p / "img_ori" / ("%.3f.jpg" % pose[0])
            if not path.is_file():
                continue
            im = cv2.imread(str(path))
            if im is None or im.shape[:2] != (cam.h, cam.w):
                continue
            uv = np.floor((uv / [cam.w, cam.h] - [0, 0.4]) * [128, 72]).astype(int)
            y = np.zeros((len(LABELS), 36, 128), np.uint8)
            inside = ((uv >= 0) & (uv < [128, 36])).all(axis=1)
            y[t[ix[inside]], uv[inside, 1], uv[inside, 0]] = 1
            for channel in y[8:]:
                channel[:] = cv2.dilate(channel, np.ones((5, 5), np.uint8))
            frames.append((input_tensor(im).astype(np.float16), y, str(path)))
            if not uniform and len(frames) >= 22:
                break
        return frames
    except (OSError, KeyError, ValueError, StopIteration, cv2.error) as e:
        print(p, type(e).__name__)
        return []


def train(root, bundle, out):
    torch.manual_seed(34)
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    packs = sorted(
        p.parent
        for p in Path(root).glob("*/*/geojson")
        if p.parent.parent.name not in ("20231024", "20230608")
    )
    data = []
    with ThreadPoolExecutor(4) as pool, open(out + ".jsonl", "x") as log:
        for batch in pool.map(pack, packs):
            for x, y, path in batch:
                print(json.dumps(path), file=log)
                data.append((x, y))
            log.flush()
            print("frames", len(data), flush=True)
    assert len(data) > 500
    x, y = map(np.stack, zip(*data))
    print("positive frame counts", dict(zip(LABELS, y.max((2, 3)).sum(0).tolist())))
    torch.cuda.set_per_process_memory_fraction(0.16)
    net = network(bundle).cuda()
    optim = torch.optim.AdamW(net.parameters(), lr=0.001)
    weights = torch.tensor(
        [6, 8, 14, 22, 5, 10, 15, 10, 40, 40, 40], device="cuda"
    ).view(1, -1, 1, 1)
    for epoch in range(22):
        losses = []
        for idx in torch.randperm(len(x)).split(20):
            a = torch.as_tensor(x[idx.numpy()], device="cuda", dtype=torch.float32)
            b = torch.as_tensor(y[idx.numpy()], device="cuda", dtype=torch.float32)
            if torch.rand(1).item() < 0.5:
                a, b = a.flip(3), b.flip(3)
            if torch.rand(1).item() < 0.45:
                a[:, 1:] *= torch.empty_like(a[:, :1]).uniform_(0.4, 1.0)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                net(a), b, pos_weight=weights
            )
            optim.zero_grad()
            loss.backward()
            optim.step()
            losses.append(loss.detach())
        print(epoch, float(torch.stack(losses).mean()), flush=True)
    torch.save({"labels": LABELS, "net": net.cpu().state_dict()}, out)


if __name__ == "__main__":
    train(*sys.argv[1:])
