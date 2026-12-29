"""Produce source-only RO context evidence with the existing offline GPU lease."""
import argparse
import gc
from pathlib import Path
import time

import cv2
import numpy as np

if __package__:
    from . import tsr_p2_source as src
else:
    import tsr_p2_source as src

HUB = Path("/root/.cache/huggingface/hub")
WEIGHTS = {
    "siglip": ("google--siglip-so400m-patch14-384", "9fdffc58afc957d1a03a25b10dba0329ab15c2a3",
               "ea2abad2b7f8a9c1aa5e49a244d5d57ffa71c56f720c94bc5d240ef4d6e1d94a"),
    "clip": ("openai--clip-vit-large-patch14", "32bd64288804d66eefd0ccbe215aa642df71cc41",
             "a2bf730a0c7debf160f7a6b50b3aaf3703e7e88ac73de7a314903141db026dcb"),
    "mapillary": ("facebook--mask2former-swin-large-mapillary-vistas-semantic",
                  "4772b6bf101d91f2534c106dc524d906aeb3c68a",
                  "72721afb6894c0b1239b9259c428996d9ca0aecbebc4efb4a2deaae0403e2ea7"),
}
# Pair prompts within each class so that the number of descriptions cannot give a class more votes.
PROMPTS = {
    "built_up": ("a town street lined with houses, sidewalks, driveways and parked cars",
                 "an urban street with apartment buildings, shops, pedestrian crossings and city traffic"),
    "divided_fast": ("a divided motorway with several lanes in one direction and a continuous median barrier",
                     "a multilane expressway with separated carriageways, motorway markings and guard rails"),
    "open_road": ("a two-way country road with a painted center line through fields and woods",
                  "an undivided rural road in the hills with oncoming traffic and trees"),
    "access": ("a low speed access lane in a parking lot, gas station or service area",
               "a small service road to shops with rows of parked cars or a vehicle entrance"),
    "junction": ("an intersection with traffic lights, side streets and turning lanes",
                 "a roundabout with crossings and several connecting roads"),
    "work_zone": ("a temporary roadworks zone with traffic cones and construction equipment",
                  "a road construction site, portable warning signs and striped barricades"),
    "unclear": ("an obstructed dashcam view where the road layout is unclear",
                "a tunnel, a ramp or a vehicle blocking the view of the road ahead"),
}
FIELDS = {2: "curb", 4: "guard_rail", 5: "barrier", 8: "crosswalk", 10: "parking",
          11: "pedestrian_area", 13: "road", 15: "sidewalk", 17: "building",
          18: "tunnel", 19: "person", 23: "zebra", 25: "mountain", 30: "vegetation",
          48: "traffic_light", 49: "sign_back", 50: "sign_front"}


# Before any scoring, mask the replaced area on the original frame. No generated image enters
# either encoder, the semantic segmenter or the independent whole-frame sign detector.
def mask_original(image, record):
    result = image.copy()
    for obj in record["objects"]:
        boxes = [obj["source_bbox"], obj["bbox"]]
        if record.get("measured_source"):
            boxes.append(record["measured_source"])
        x, y = min(b[0] for b in boxes), min(b[1] for b in boxes)
        u, v = max(b[2] for b in boxes), max(b[3] for b in boxes)
        pad = max(3, round(.10 * max(u - x, v - y)))
        result[max(0, y-pad):v+pad, max(0, x-pad):u+pad] = 127
    return result


def model_path(kind):
    name, rev, pin = WEIGHTS[kind]
    d = HUB / ("models--" + name) / "snapshots" / rev
    src.require(src.file_sha(d / "model.safetensors") == pin, "model drift: " + kind)
    return d


def dual_model(kind, concepts=PROMPTS):
    import torch
    import torch.nn.functional as F
    from transformers import CLIPModel, CLIPProcessor, SiglipModel, SiglipProcessor
    path = model_path(kind)
    model_class, processor_class = ((SiglipModel, SiglipProcessor) if kind == "siglip"
                                     else (CLIPModel, CLIPProcessor))
    proc = processor_class.from_pretrained(str(path), local_files_only=True)
    model = model_class.from_pretrained(str(path), local_files_only=True,
                                        torch_dtype=torch.float16).eval().to("cuda")
    prompts = ["a dashcam photo of " + p for group in concepts.values() for p in group]
    texts = proc.tokenizer(prompts, padding="max_length", truncation=True, return_tensors="pt",
                           max_length=64 if kind == "siglip" else 77).to("cuda")
    # SigLIP was trained with fixed-length padded text. CLIP requires its attention mask.
    if kind == "siglip":
        texts.pop("attention_mask", None)
    vec = F.normalize(model.get_text_features(**texts).float(), dim=-1)
    bank = F.normalize(vec.reshape(len(concepts), 2, -1).mean(dim=1), dim=-1)

    def forward(images, records):
        # Preserve both sides of the road. CLIP's default center crop would discard them.
        from PIL import Image
        size = 384 if kind == "siglip" else 224
        pixels = [Image.fromarray(cv2.cvtColor(mask_original(im, row), cv2.COLOR_BGR2RGB))
                  .resize((size, size), Image.Resampling.BICUBIC) for im, row in zip(images, records)]
        batch = proc.image_processor(images=pixels, return_tensors="pt")["pixel_values"]
        code = model.get_image_features(pixel_values=batch.to("cuda", dtype=torch.float16))
        scores = F.normalize(code.float(), dim=-1) @ bank.T
        src.require(bool(torch.isfinite(scores).all()), "non-finite similarities")
        return [dict(zip(concepts, map(lambda s: round(s, 7), row))) for row in scores.cpu().tolist()]
    return forward


def segmenter(measure=None):
    import torch
    from transformers import Mask2FormerForUniversalSegmentation, Mask2FormerImageProcessor
    path = model_path("mapillary")
    proc = Mask2FormerImageProcessor.from_pretrained(str(path), local_files_only=True)
    model = Mask2FormerForUniversalSegmentation.from_pretrained(
        str(path), local_files_only=True).eval().to("cuda")
    labels = model.config.id2label
    src.require(labels[13] == "Road" and labels[50] == "Traffic Sign (Front)"
                and labels[17] == "Building" and labels[4] == "Guard Rail", "segmenter labels")

    def forward(images, records):
        inputs = proc(images=[cv2.cvtColor(im, cv2.COLOR_BGR2RGB) for im in images],
                      size={"height": 384, "width": 672}, return_tensors="pt").to("cuda")
        # The source-only segmenter also supplies traffic-sign mask support.
        with torch.autocast("cuda", dtype=torch.float16):
            pred = model(**inputs)
        src.require(bool(torch.isfinite(pred.class_queries_logits).all())
                    and bool(torch.isfinite(pred.masks_queries_logits).all()), "invalid masks")
        labels = proc.post_process_semantic_segmentation(pred, target_sizes=[(384, 672)] * len(images))
        out = []
        for label, row in zip(labels, records):
            ids = label.cpu().numpy()
            frequencies = np.bincount(ids.ravel(), minlength=65) / ids.size
            result = {name: round(float(frequencies[k]), 7) for k, name in FIELDS.items()}
            if measure is not None:
                result.update(measure(ids, row))
            out.append(result)
        return out
    return forward

def sign_detector():
    from tsr_p0_engine import BASELINE, BASE_SHA, NAMES, PinnedDetector
    detector = PinnedDetector(BASELINE, BASE_SHA)

    def forward(images, records):
        found = []
        for result, image in zip(detector.predict(images, conf=.35, imgsz=1280), images):
            h, w = image.shape[:2]
            boxes = []
            for x, y, u, v, score, cls in result.boxes.data.cpu().tolist():
                box = [max(0, round(x)), max(0, round(y)), min(w, round(u)), min(h, round(v))]
                if box[2] > box[0] and box[3] > box[1]:
                    boxes.append(dict(box=box, score=round(score, 6), family=NAMES[int(cls)]))
            found.append(boxes)
        return found
    return forward


def delta_in_neighbors(source, result, record):
    """Compare to a no-edit JPEG95 control, including on the interior of each other box."""
    ok, jpeg = cv2.imencode(".jpg", source, [cv2.IMWRITE_JPEG_QUALITY, 95])
    src.require(ok and result.shape == source.shape, "JPEG control")
    control = cv2.imdecode(jpeg, cv2.IMREAD_COLOR)
    edits = {o["target_id"] for o in record["objects"]}
    rows = []
    for t in record["frame"]["targets"]:
        if t["target_id"] in edits:
            continue
        x, y, u, v = t["box"]
        diff = cv2.absdiff(control[y:v, x:u], result[y:v, x:u]).max(axis=2)
        dx, dy = (u-x)//6, (v-y)//6
        core = diff[dy:v-y-dy, dx:u-x-dx]
        rows.append(dict(target_id=t["target_id"], pixels=int((diff >= 24).sum()),
                         core_pixels=int((core >= 24).sum()), core_size=int(core.size),
                         max_delta=int(diff.max())))
    return rows


def control(images, records):
    data = []
    for im, rec in zip(images, records):
        path = src.PACK / (rec["frame"]["frame_id"] + ".jpg")
        raw = src.checked(path, rec["image_sha256"])
        result = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        data.append(delta_in_neighbors(im, result, rec))
    return data


def observe(directory, limit=None):
    root = src.environment(directory)
    import torch
    import transformers
    from tsr_p0_engine import BASE_SHA
    from tsr_p0_pipeline import exclusive
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    data = src.records(src.PACK)
    src.sources(data)
    ids = sorted(data)
    if limit is not None:
        src.require(0 < limit < len(ids), "invalid smoke size")
        ids = ids[:limit]
    identity = dict(schema=1, source_manifest=src.PIN, task_pin=src.TASK_PIN,
                    reserved=src.RESERVED, count=len(ids), smoke=limit is not None,
                    code={p.name: src.file_sha(p) for p in (Path(__file__), Path(src.__file__))},
                    models={k: list(v) for k, v in WEIGHTS.items()}, independent=BASE_SHA,
                    torch=str(torch.__version__), transformers=transformers.__version__, cv2=cv2.__version__)
    stages = (("delta", lambda: control, 8), ("independent", sign_detector, 4),
              ("siglip", lambda: dual_model("siglip"), 12), ("clip", lambda: dual_model("clip"), 16),
              ("mapillary", segmenter, 4))
    with exclusive(root), torch.inference_mode():
        src.put(root / "identity.json", identity)
        results = {}
        for name, make, batch in stages:
            out = root / (name + ".json")
            if not out.exists():
                from contextlib import nullcontext
                start = time.monotonic()
                with (nullcontext() if name == "delta" else src.lease()):
                    if name != "delta":
                        torch.cuda.set_per_process_memory_fraction(.60)
                    model = make()
                    values = {}
                    for i in range(0, len(ids), batch):
                        keys = ids[i:i + batch]
                        records = [data[fid] for fid in keys]
                        pictures = [src.original(r["frame"]) for r in records]
                        observed = model(pictures, records)
                        src.require(len(keys) == len(observed), "partial model response")
                        values.update(zip(keys, observed))
                        if (i // batch) % 20 == 0 or len(values) == len(ids):
                            print(name, len(values), "/", len(ids), round(time.monotonic() - start, 2), flush=True)
                    del model
                    gc.collect()
                    if name != "delta":
                        torch.cuda.empty_cache()
                src.put(out, dict(identity=src.file_sha(root / "identity.json"), rows=values))
            stage = src.read(out)
            src.require(stage["identity"] == src.file_sha(root / "identity.json")
                        and sorted(stage["rows"]) == ids, "stale or incomplete observation")
            results[name] = src.file_sha(out)
        src.put(root / "complete.json", dict(identity=src.file_sha(root / "identity.json"), files=results))
        print("observations", len(ids), src.file_sha(root / "complete.json"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--smoke", type=int)
    args = parser.parse_args()
    observe(args.directory, args.smoke)
