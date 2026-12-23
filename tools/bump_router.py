"""Compact distillation model. Scores schedule verification, never create hits."""

import hashlib
import io
import threading
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn


def head():
    return nn.Sequential(
        nn.Dropout(0.25),
        nn.Linear(1536, 128),
        nn.BatchNorm1d(128),
        nn.SiLU(),
        nn.Dropout(0.25),
        nn.Linear(128, 3),
    )


def backbone():
    from ultralytics import YOLO

    model = Path(__file__).resolve().parent / "weights" / "yolo26n.pt"
    if not model.is_file():
        raise FileNotFoundError(model)
    if (
        hashlib.sha256(model.read_bytes()).hexdigest()
        != "9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef"
    ):
        raise ValueError("YOLO26n backbone does not match RC3")
    body = YOLO(str(model)).model.model[:10].eval()
    return body.cuda().half() if torch.cuda.is_available() else body.float()


def features(body, arr):
    x = arr.to(next(body.parameters())).permute(0, 3, 1, 2) / 255
    layers = []
    for i, layer in enumerate(body):
        x = layer(x)
        if i in (4, 6, 8, 9):
            layers.extend([x.mean((2, 3)), x.amax((2, 3))])
    return torch.cat(layers, 1).float()


class FeatureRouter(nn.Module):
    def __init__(self, state):
        super().__init__()
        self.body = backbone()
        device = next(self.body.parameters()).device
        self.mu, self.std = state["mu"].to(device), state["std"].to(device)
        self.head = head()
        self.head.load_state_dict(state["head"])
        self.head.eval().to(device)

    def forward(self, arr):
        values = features(self.body, arr)
        return self.head(((values - self.mu) / self.std).clip(-6, 6)).cpu()


VERSION = "bump-router-1.1-rc3"
_local = threading.local()


class Router:
    def __init__(self, path):
        import perception_pipeline as core
        if core.service_endpoint():
            if Path(path).resolve() != Path(core.checked_path("router")).resolve():
                raise ValueError("router differs from service profile")
            self.net = None
            self.digest = core.manifest()["specialists"]["router"]["sha256"]
            self.last, self.prior = None, {}
            return
        raw = Path(path).read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        if (
            Path(path).name == VERSION + ".pt"
            and self.digest
            != "7b4b335b1f2fb2d0eb6dfec04dbbea157025da1219d8ef1fa7eb55c249461c59"
        ):
            raise ValueError("RC3 router checksum mismatch")
        self.net = FeatureRouter(
            torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
        )
        self.last = None
        self.prior = {}

    @torch.inference_mode()
    def select(self, ref, regions):
        group, number, _ = ref.rsplit("/", 2)
        index = int(number)
        previous = self.prior if self.last == (group, index - 1) else {}
        self.last = (group, index)
        self.prior = {}
        if not regions:
            return [], 0
        arr = np.stack([cv2.resize(np.asarray(c), (224, 160)) for _, c in regions])
        if self.net is None:
            from perception_engine import bump_scores
            scores = bump_scores(arr)
        else:
            scores = self.net(torch.from_numpy(arr)).numpy()
        if scores.shape != (len(regions), 3) or not np.isfinite(scores).all():
            return regions, 0
        picked = []
        extra = 0
        for (box, crop), (score, _, _) in zip(regions, scores):
            self.prior[box] = float(score)
            # A prior can add work, never make a detection or veto a new one.
            if score >= -1.8:
                picked.append((box, crop))
            elif previous.get(box, -10) > -1.0 and score >= -2.7:
                picked.append((box, crop))
                extra += 1
        return picked, extra


def route(im, ref, regions, path):
    import perception_pipeline as core
    key = (path, core.service_endpoint())
    if getattr(_local, "path", None) != key:
        _local.router = Router(path)
        _local.path = key
    router = _local.router
    picked, extra = router.select(ref, regions)
    im._bump_route = (len(regions), len(picked), extra, router.digest)
    return picked
