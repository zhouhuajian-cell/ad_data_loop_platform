"""A second view of road layout. Keep the first observations and all reserved frames untouched."""
import argparse
import gc
from pathlib import Path
import time

import numpy as np

if __package__:
    from . import tsr_p2_source as src, tsr_p2_observe as observe
else:
    import tsr_p2_source as src
    import tsr_p2_observe as observe

CONCEPTS = {
    "village": ("a road through a village lined by houses, gates and garden fences",
                "a street through a small settlement, driveways on both sides of the road"),
    "city": ("a town street with shopfronts, parking, curbs and pedestrian sidewalks",
             "a city avenue lined with apartment blocks and traffic lights"),
    "ordinary": ("an undivided rural two way road with an oncoming lane just across the center line",
                 "a single carriageway outside town with oncoming traffic and no median barrier"),
    "motorway": ("several lanes of motorway traffic going the same way with a continuous divider on the left",
                 "an uninterrupted highway main line, divided carriageways and a physical center barrier"),
    "junction": ("a traffic circle with a center island and side streets leading off",
                 "a road junction, an off ramp and traffic islands with branching lanes"),
    "work": ("a road construction work site with temporary cones and striped posts",
             "temporary traffic separators and road construction barriers in the lane"),
}


def layout(ids, record):
    """Sample the visible road boundary to the left of the camera, not a global rail total."""
    h, w = ids.shape
    guard = (ids == 4) | (ids == 5)
    road = (ids == 13) | (ids == 24) | (ids == 23)
    # A left barrier should lie beside the ego roadway at multiple depths. Pavement at the
    # same scanline can stop short of the barrier by a few pixels of curb or shoulder.
    bands = []
    for lo, hi in ((.44, .54), (.54, .61), (.61, .72), (.72, .83)):
        active = adjacent = 0
        for y in range(round(h * lo), round(h * hi)):
            near = np.flatnonzero(road[y, :w//2])
            if not near.size or near[-1] < w * .40:
                continue
            active += 1
            rail = np.flatnonzero(guard[y, :w//2])
            if not rail.size:
                continue
            x = int(rail[-1])
            to_right = road[y, x+1:min(x+int(.08*w), w//2+1)]
            adjacent += int(x > .01*w and len(to_right) and to_right.mean() > .40)
        bands.append([active, adjacent])
    front = ids == 50
    back = ids == 49
    frame = record["frame"]
    x, y, u, v = record["objects"][0]["source_bbox"]
    sy = slice(int(y*h/frame["height"]), int(np.ceil(v*h/frame["height"])))
    sx = slice(int(x*w/frame["width"]), int(np.ceil(u*w/frame["width"])))
    return dict(left_guard=round(float(guard[:, :w//2].mean()), 6),
                right_guard=round(float(guard[:, w//2:].mean()), 6), bands=bands,
                sign_face=round(float(front[sy, sx].mean()), 6),
                sign_reverse=round(float(back[sy, sx].mean()), 6))


def extract(directory):
    root = src.environment(directory)
    import cv2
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
        src.put(root / "layout-input.json", stamp)
        cache = {k: {} for k in keys}
        for name in ("siglip", "clip", "pixels"):
            out = root / ("layout-" + name + ".json")
            if not out.exists():
                values = {}
                step = 4 if name == "pixels" else 12
                with src.lease():
                    torch.cuda.set_per_process_memory_fraction(.6)
                    predict = observe.segmenter(layout) if name == "pixels" else observe.dual_model(name, CONCEPTS)
                    start = time.monotonic()
                    for i in range(0, len(keys), step):
                        batch = keys[i:i+step]
                        rows = [data[k] for k in batch]
                        images = [src.original(row["frame"]) for row in rows]
                        values.update(zip(batch, predict(images, rows)))
                        if i % 240 == 0 or len(values) == len(keys):
                            print(name, len(values), round(time.monotonic() - start, 1), flush=True)
                    del predict
                    gc.collect()
                    torch.cuda.empty_cache()
                src.put(out, values)
            values = src.read(out)
            src.require(sorted(values) == keys, "partial layout evidence")
            for k in keys:
                cache[k][name] = values[k]
        src.put(root / "layout.json", dict(identity=stamp, rows=cache))
        print("layout", len(keys), src.file_sha(root / "layout.json"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    extract(parser.parse_args().directory)
