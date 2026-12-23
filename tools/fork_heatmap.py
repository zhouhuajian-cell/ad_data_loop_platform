"""Offline directed point proposals from RGB luminance, independent of box proposals."""

import cv2
import numpy as np
import torch
from lane_net import model, preprocess


def load_model(file):
    net = model(2)
    net.load_state_dict(torch.load(file, map_location="cpu", weights_only=True))
    return net.eval()


def peaks(scores, shape):
    height, width = shape
    for channel, side in enumerate(("left", "right")):
        z = scores[channel]
        y, x = np.where((z >= 0.7) & (z == cv2.dilate(z, np.ones((5, 5), np.uint8))))
        for i in np.argsort(-z[y, x]):
            yield [
                side,
                round((x[i] + 0.5) * width / 128),
                round(((y[i] + 0.5) / 72 + 0.4) * height),
                round(float(z[y[i], x[i]]), 5),
            ]


@torch.inference_mode()
def infer(nets, gray):
    inp = torch.from_numpy(preprocess(gray))[None]
    pair = torch.cat([inp, inp.flip(3)])
    for net in nets:
        z = net(pair).sigmoid()
        avg = (z[0] + z[1].flip((0, 2))) / 2
        yield list(peaks(avg.numpy(), gray.shape))
