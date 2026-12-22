"""Experimental road paint and point heads for RGB-only mining."""

import numpy as np
import cv2
from lane_net import preprocess, model

LABELS = (
    "white_solid",
    "white_dash",
    "yellow_solid",
    "yellow_dash",
    "crosswalk",
    "stop",
    "longitudinal",
    "gore",
    "diverge",
    "converge",
    "transition",
)


def input_tensor(bgr):
    gray = preprocess(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY))
    h = len(bgr)
    b, g, r = cv2.split(
        cv2.resize(
            bgr[int(0.4 * h) : int(0.9 * h)], (512, 144), interpolation=cv2.INTER_AREA
        ).astype(np.float32)
    )
    return np.stack([*gray, (r - b) / 64, (g - b) / 64])


def network(init=None):
    import torch

    net = model(len(LABELS))
    net[0][0] = torch.nn.Conv2d(4, 12, 3, stride=2, padding=1, bias=False)
    if init:
        state = torch.load(init, map_location="cpu", weights_only=True)["lanes"]
        state["0.0.weight"] = torch.cat(
            [state["0.0.weight"], torch.zeros_like(state["0.0.weight"])], dim=1
        )
        net.load_state_dict(
            {k: v for k, v in state.items() if not k.startswith("7.")}, strict=False
        )
    return net


def predict(net, images):
    import torch

    x = torch.from_numpy(np.stack([input_tensor(im) for im in images]))
    with torch.inference_mode():
        a, b = net(torch.cat([x, x.flip(3)])).chunk(2)
        return ((a + b.flip(3)) / 2).sigmoid().numpy()
