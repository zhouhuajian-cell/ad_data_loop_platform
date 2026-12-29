"""Counterbalance option order on masked RO street views and original target crops."""
import argparse
from pathlib import Path
import time

import cv2
from PIL import Image

if __package__:
    from . import tsr_p2_source as src
    from .tsr_p2_observe import mask_original, HUB
else:
    import tsr_p2_source as src
    from tsr_p2_observe import mask_original, HUB


SNAPSHOT = HUB / "models--Qwen--Qwen2-VL-2B-Instruct/snapshots/895c3a49bc3fa70a340399125c650a463535e71c"
WEIGHTS = ["994ac2b03f97de8bc647d0fe5eba2e4b632b3e28dc03574c29bdfc36cf47e1b9",
           "92540d8353c8d226a589a3b179bdb33851c970ee2cc2ac7ba035f79425e7b833"]
STREET = {
    "built_up": "street through a town or village, houses and entrances or sidewalks along the road",
    "divided_fast": "divided highway with a continuous physical median AND several lanes going our way",
    "open_road": "ordinary undivided road outside a town, two directions separated by a painted line",
    "other": "a ramp, roundabout, parking area, or access road",
    "unclear": "unclear or not enough visible information",
}
PANEL = {
    "speed_limit": "red circular rim around a number indicating a speed limit",
    "crosswalk": "a pedestrian walking on a zebra crossing on a blue square sign",
    "other": "a different traffic sign facing the camera",
    "non_sign": "back of a sign, advertisement or not a traffic sign",
    "unclear": "unclear or too small to identify the symbol",
}


def prompt(options, order, question):
    return (question + " Choose the best match. " +
            " ".join(chr(65 + i) + ": " + options[k] + "." for i, k in enumerate(order)) +
            " Answer with a single capital letter only.")


def make_judge():
    import torch
    from transformers import AutoProcessor, Qwen2VLForConditionalGeneration
    for i, pin in enumerate(WEIGHTS, 1):
        src.require(src.file_sha(SNAPSHOT / ("model-%05d-of-00002.safetensors" % i)) == pin,
                    "Qwen weights changed")
    proc = AutoProcessor.from_pretrained(str(SNAPSHOT), local_files_only=True)
    proc.tokenizer.padding_side = "left"
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        str(SNAPSHOT), local_files_only=True, torch_dtype=torch.bfloat16,
        attn_implementation="sdpa").eval().to("cuda")
    # Keep only the requested next-token projection, avoiding a full vocabulary at every pixel.
    ids = [proc.tokenizer.encode(letter, add_special_tokens=False) for letter in "ABCDE"]
    src.require(all(len(v) == 1 for v in ids), "unexpected vote vocabulary")
    weights = model.lm_head.weight[[v[0] for v in ids]].clone()
    model.lm_head = torch.nn.Linear(weights.size(1), len(ids), bias=False)
    model.lm_head.weight = torch.nn.Parameter(weights, requires_grad=False)

    def vote(views, options, question):
        keys = list(options)
        # Rotate so no choice keeps the same position.
        orders = [keys, keys[2:] + keys[:2]]
        answers = [[] for _ in views]
        for order in orders:
            query = prompt(options, order, question)
            message = [dict(role="user", content=[dict(type="image"), dict(type="text", text=query)])]
            text = proc.apply_chat_template(message, tokenize=False, add_generation_prompt=True)
            batch = proc(text=[text] * len(views), images=views, padding=True, return_tensors="pt").to("cuda")
            logits = model(**batch, use_cache=False).logits[:, -1].float()
            src.require(bool(torch.isfinite(logits).all()), "invalid visual answer")
            for pair, scores in zip(answers, logits.softmax(-1).cpu().tolist()):
                pair.append({k: round(s, 7) for k, s in zip(order, scores)})
        return answers
    return vote


def views(record):
    image = src.original(record["frame"])
    masked = mask_original(image, record)
    sign = record["objects"][0]
    x, y, u, v = record.get("measured_source") or sign["source_bbox"]
    pad = max(2, int(max(u - x, v - y) * .12))
    crop = image[max(y-pad, 0):v+pad, max(x-pad, 0):u+pad]
    def resize(im, size):
        return Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)).resize(size, Image.Resampling.BICUBIC)
    return resize(masked, (560, 308)), resize(crop, (168, 168))


def judge(directory, smoke):
    root = src.environment(directory)
    import torch
    from tsr_p0_pipeline import exclusive
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    records = src.records(src.PACK, full=False)
    src.sources(records)
    ids = sorted(records)
    if smoke:
        ids = ids[:8]
    details = dict(model=SNAPSHOT.name, weights=WEIGHTS, source_manifest=src.PIN, smoke=smoke,
                   code=src.file_sha(Path(__file__)), source_code=src.file_sha(Path(src.__file__)),
                   observer=src.file_sha(Path(__file__).with_name("tsr_p2_observe.py")))
    out = root / ("judge-smoke.json" if smoke else "judge.json")
    with exclusive(root), torch.inference_mode():
        if out.exists():
            saved = src.read(out)
            src.require(saved["identity"] == details and sorted(saved["rows"]) == ids, "stale judge")
            print("verified existing", len(ids), src.file_sha(out))
            return
        rows = {}
        start = time.monotonic()
        with src.lease():
            torch.cuda.set_per_process_memory_fraction(.60)
            vote = make_judge()
            for i in range(0, len(ids), 4):
                keys = ids[i:i + 4]
                streets, signs = zip(*(views(records[k]) for k in keys))
                contexts = vote(list(streets), STREET,
                                "Which description best fits the road the camera vehicle is driving on? "
                                "Ignore the small mask and signs. A roadside guardrail alone is not a median.")
                panels = vote(list(signs), PANEL, "What is at the center of this small photograph?")
                for key, street, sign in zip(keys, contexts, panels):
                    rows[key] = dict(street=street, sign=sign)
                if i % 80 == 0 or len(rows) == len(ids):
                    print("judged", len(rows), "/", len(ids), round(time.monotonic() - start, 1), flush=True)
        src.require(sorted(rows) == ids, "incomplete judge")
        src.put(out, dict(identity=details, rows=rows))
        print("judge", len(ids), src.file_sha(out), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    judge(args.directory, args.smoke)
