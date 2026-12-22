"""Train the experimental bump router on versioned video references and teacher metadata.
Paths is a JSON list. Teacher JSONL starts with a count, followed by batches of
[frame position, crop box, [positive score, gap, class]]. No media are written.
"""

import argparse
import json
from pathlib import Path
import torch, cv2, numpy as np
import bump_router as br
import bump_stream as bs
import modular_bump as mb


@torch.no_grad()
def extract(paths):
    net = br.backbone()

    def features(arr):
        return br.features(net, torch.from_numpy(np.stack(arr)))

    buf = []
    keys = []
    z = []
    for i, p in enumerate(paths):
        im = bs.raw_rgb(p)
        for b, c in mb.active_windows(im):
            keys.append((i, b))
            buf.append(cv2.resize(np.asarray(c), (224, 160)))
        if len(buf) >= 96:
            z.append(features(buf))
            buf = []
    if buf:
        z.append(features(buf))
    return keys, torch.cat(z)


def train(manifest, teacher, output):
    paths = json.loads(manifest.read_text(encoding="utf-8"))
    lines = teacher.read_text(encoding="utf-8").splitlines()
    if int(lines[0]) != len(paths):
        raise ValueError("Teacher and manifest count differ")
    keys, x = extract(paths)
    scores = {(i, tuple(b)): s for l in lines[1:] for i, b, s in json.loads(l)}
    if set(keys) != set(scores):
        raise ValueError("Teacher window mismatch")
    y = torch.tensor(
        [min(scores[k][0] - 0.14, scores[k][1] - 0.005) for k in keys], device="cuda"
    )
    mu = x.mean(0)
    std = x.std(0).clamp_min(0.05)

    def norm(z):
        return ((z - mu) / std).clip(-6, 6)

    X = norm(x)

    torch.manual_seed(71)
    target = torch.stack(
        [(y / 0.015).clip(-4, 2), (y >= 0).float(), (y >= -0.01).float()], 1
    )
    head = br.head().cuda()
    opt = torch.optim.AdamW(head.parameters(), lr=0.003)
    pos = torch.where(y >= 0)[0]
    for epoch in range(32):
        ix = torch.cat([torch.arange(len(y), device="cuda"), pos.repeat(3)])
        ix = ix[torch.randperm(len(ix), device="cuda")]
        for j in ix.split(512):
            z = head(X[j])
            loss = torch.nn.functional.smooth_l1_loss(
                z[:, 0], target[j, 0]
            ) + torch.nn.functional.binary_cross_entropy_with_logits(
                z[:, 1:], target[j, 1:]
            )
            opt.zero_grad()
            loss.backward()
            opt.step()
    head.eval()
    torch.save(
        dict(
            mu=mu.cpu(),
            std=std.cpu(),
            head={k: v.cpu() for k, v in head.state_dict().items()},
        ),
        output,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "teacher", "output"):
        ap.add_argument(name, type=Path)
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    train(**vars(ap.parse_args()))
