"""Identify sensitive original panel types. Scores are hints, never original annotations."""
import argparse
import gc
from pathlib import Path

import cv2
import numpy as np

if __package__:
    from . import tsr_p2_source as src, tsr_p2_observe as observe
else:
    import tsr_p2_source as src
    import tsr_p2_observe as observe


CLASSES = {
    "route": ("a large green or blue highway direction board with place names and arrows",
              "a rectangular roadside direction sign with lines of text, route numbers and junction symbols"),
    "chevron": ("a red and white chevron marker with a luminous yellow square border",
                "a red arrowhead pointing into a bend on a square road marker"),
    "crossing": ("a blue square pedestrian crossing sign with a white triangle and a walking person",
                 "a person on a zebra crossing inside a blue square traffic sign"),
    "mandatory": ("a blue circular mandatory road sign with white arrows",
                  "a blue round keep left or right traffic island sign"),
    "warning": ("a triangular red border warning sign with a black symbol",
                "a red triangular road hazard sign"),
    "yield": ("a red and white inverted triangle yield sign",
              "a triangular give way traffic sign pointing down"),
    "parking": ("a parking sign with a white P on a blue square",
                "a disabled parking sign or public transport stop sign"),
    "no_parking": ("a circular blue and red no stopping traffic sign with a diagonal cross",
                   "a circular no parking road sign with blue background and red slash"),
    "end_speed": ("a black number crossed by black diagonal stripes on a white circular sign",
                  "the end of a speed limit sign crossed out with diagonal lines"),
    "speed": ("a white circular speed limit sign with a black number and a red border",
              "a round road sign showing only a speed limit number in kilometers per hour"),
    "other_ban": ("a circular red road sign prohibiting overtaking with two cars",
                  "a circular red restriction or no entry sign with vehicles, a barred turn or truck"),
    "dimension": ("a round maximum width or height restriction sign in meters with arrows and decimals",
                  "a circular heavy vehicle weight restriction sign in tons"),
    "other": ("a billboard, rear of a panel, vehicle sticker or non road sign",
              "a photo of a pole, traffic light, or an unreadable small object"),
}
SPEEDS = (10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 110, 120, 130)
CONCEPTS = dict(CLASSES, **{str(n): ("a round speed limit sign reading %d" % n,
                                     "a European maximum speed %d km/h sign" % n) for n in SPEEDS})


def describe(scores):
    out = {}
    for key, names in (("family", CLASSES), ("number", map(str, SPEEDS))):
        ranked = sorted(names, key=scores.get, reverse=True)
        out[key] = ranked[0]
        out[key + "_margin"] = round(scores[ranked[0]] - scores[ranked[1]], 6)
    return out


def crop(row):
    im = src.original(row["frame"])
    x, y, u, v = row.get("measured_source") or row["objects"][0]["source_bbox"]
    roi = im[y:v, x:u]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    h, s, val = cv2.split(hsv)
    vivid = (s > 55) & (val > 35)
    def ratio(condition):
        return round(float(np.mean(vivid & condition)), 5)
    colors = dict(green=ratio((h >= 36) & (h <= 94)), blue=ratio((h > 94) & (h <= 137)),
                  yellow=ratio((h > 16) & (h < 36)), red=ratio((h <= 12) | (h >= 165)))
    pad = max(2, round(.075 * max(u-x, v-y)))
    return im[max(0, y-pad):v+pad, max(0, x-pad):u+pad], colors


def extract(directory):
    root = src.environment(directory)
    import torch
    from tsr_p0_pipeline import exclusive
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    data = src.records(src.PACK, full=False)
    src.sources(data)
    keys = sorted(data)
    stamp = dict(source_manifest=src.PIN, task_pin=src.TASK_PIN,
                 scripts={p.name: src.file_sha(p) for p in (Path(__file__), Path(observe.__file__),
                                                              Path(src.__file__))})
    with exclusive(root), torch.inference_mode():
        src.put(root / "panel-input.json", stamp)
        cache = {k: {} for k in keys}
        for name in ("siglip", "clip"):
            with src.lease():
                torch.cuda.set_per_process_memory_fraction(.60)
                predict = observe.dual_model(name, CONCEPTS)
                for i in range(0, len(keys), 12):
                    batch = keys[i:i+12]
                    images, colors = zip(*(crop(data[k]) for k in batch))
                    # Crops are source-only. Pass no regions to redact inside the source crop.
                    result = predict(images, [dict(objects=[]) for k in batch])
                    src.require(len(result) == len(batch), "incomplete panels")
                    for key, scores, fractions in zip(batch, result, colors):
                        cache[key][name] = describe(scores)
                        cache[key]["colors"] = fractions
                    if i % 240 == 0 or i+12 >= len(keys):
                        print(name, i+len(batch), flush=True)
                del predict
                gc.collect()
                torch.cuda.empty_cache()
        src.put(root / "panels.json", dict(identity=stamp, rows=cache))
        print("panels", len(keys), src.file_sha(root / "panels.json"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    extract(parser.parse_args().directory)
