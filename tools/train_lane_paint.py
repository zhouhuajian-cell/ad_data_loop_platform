from concurrent.futures import ThreadPoolExecutor
from lane_paint import samples
import torch
import sys
from lane_geo_training import *


def extract(p):
    try:
        c = Camera(p)
        cs = records(p)
        nodes = list(junctions(p, cs))
        rows = [
            (v, int(name.startswith("黄")))
            for _, name, v in cs
            if name.startswith(("黄色实线", "黄色虚线", "白色实线", "白色虚线"))
        ]
        xyz = np.concatenate([v for v, t in rows])
        labels = np.concatenate([np.full(len(v), t) for v, t in rows])
        batch = []
        for row in c.pose[:: max(1, len(c.pose) // 45)]:
            ix, uv = c.project(xyz, row)
            if not len(ix):
                continue
            if not labels[ix].any() and len(batch) >= 2:
                continue
            path = p / "img_ori" / ("%.3f.jpg" % row[0])
            if not path.is_file():
                continue
            im = cv2.imread(str(path))
            if im is None or im.shape[:2] != (c.h, c.w):
                continue
            feat, valid = samples(im[:, :, ::-1], uv)
            if valid.mean() < 0.45:
                continue
            batch.append((feat[valid][::3], labels[ix][valid][::3], str(path)))
            if len(batch) >= 16:
                break
        return batch, nodes
    except (OSError, ValueError, KeyError, StopIteration, cv2.error) as e:
        print(p, type(e).__name__)
        return [], []


def fit(root, out):
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.manual_seed(27)
    packs = sorted(
        p.parent
        for p in Path(root).glob("*/*/geojson")
        if p.parent.parent.name not in ("20231024", "20230608")
    )
    data = []
    with ThreadPoolExecutor(4) as pool, open(out + ".jsonl", "x") as fp, open(
        out + ".nodes", "x"
    ) as graph:
        for p, (batch, nodes) in zip(packs, pool.map(extract, packs)):
            print(json.dumps([str(p), nodes]), file=graph, flush=True)
            for x, y, path in batch:
                print(json.dumps(path), file=fp, flush=True)
                data.append((x, y))
            print(p.name, len(batch), len(nodes), len(data), flush=True)
    x = torch.tensor(np.concatenate([x for x, y in data]), dtype=torch.float32)
    y = torch.tensor(np.concatenate([y for x, y in data]), dtype=torch.float32)
    print(len(x), int(y.sum()))
    assert y.sum() > 100 and (1 - y).sum() > 100
    mean = x.mean(0)
    std = x.std(0).clamp_min(0.01)
    x = (x - mean) / std
    nn = torch.nn
    net = nn.Sequential(
        nn.Linear(x.size(1), 32),
        nn.ReLU(),
        nn.Linear(32, 16),
        nn.ReLU(),
        nn.Linear(16, 1),
    )
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=(1 - y).sum() / y.sum())
    for epoch in range(24):
        for idx in torch.randperm(len(x)).split(512):
            opt.zero_grad()
            loss = loss_fn(net(x[idx]).flatten(), y[idx])
            loss.backward()
            opt.step()
    with open(out, "x") as fp:
        json.dump(
            dict(
                mean=mean.tolist(),
                std=std.tolist(),
                layers=[
                    (layer.weight.tolist(), layer.bias.tolist())
                    for layer in net
                    if isinstance(layer, nn.Linear)
                ],
            ),
            fp,
        )


if __name__ == "__main__":
    fit(*sys.argv[1:])
