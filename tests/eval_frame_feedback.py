"""Read-only retrieval benchmark. Use the original Mapillary FAISS snapshot."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "tools"))
from frame_feedback import feedback, semantic_score, fuse_reference


def parts(name):
    return json.loads((ROOT / name).read_bytes())["splits"]


def counts(prediction, truth):
    pos, skip = map(set, truth[:2])
    hit = set(np.flatnonzero(prediction)) - skip
    return len(hit & pos), len(hit - pos), len(pos - hit)


def history(old, name):
    ids, labels = [], []
    for part in old.values():
        if name not in part["truth"]:
            continue
        yes, skip = part["truth"][name][:2]
        for i, idx in enumerate(part["ids"]):
            if i in skip:
                continue
            if name in ("park", "cross") and not any(
                lo <= i < hi for lo, hi in part["special_ranges"]
            ):
                continue
            ids.append(idx)
            labels.append(int(i in yes))
    return ids, labels


QUERIES = [
("dog",["a person walking a dog on a leash","pedestrian with a pet dog"],["a pedestrian walking alone","a dog on its own"]),
("stroller",["a person pushing a baby stroller","parent walking with a baby carriage"],["a shopping cart","a wheelchair","an adult walking alone"]),
("chair",["a wheelchair user on a street","a person sitting in a wheelchair"],["a cyclist","a stroller","a chair"]),
("load",["a bicycle carrying a heavy load","a cargo bicycle loaded with goods"],["an empty bicycle","a person walking","a motorcycle"])]

def reference_matches(index, old, sample, metadata):
    """Use the same cropped reference per category as the production comparison."""
    import io
    from unittest.mock import patch
    import frame_screen as screen
    for key, (offset, *crop) in zip(("cone", "post", "bump", "barrier", "fence"),
                                    parts_refs()):
        image = screen.read_image(metadata[old["list"]["ids"][offset]]["path"])[1]
        buf = io.BytesIO()
        image.crop([round(a*b) for a, b in zip(image.size*2, crop)]).save(buf, format="PNG")
        ref = buf.getvalue()
        config = dict(mode="image", similarity=.72, expand=True,
                      reference_sha256=screen.sha(ref))
        with patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(ref))):
            model = screen.Matcher(config, None)
        ids = sample["ids"]
        hits = []
        for i in range(0, len(ids), 6):
            ims = [screen.read_image(metadata[idx]["path"])[1] for idx in ids[i:i+6]]
            hits.extend(model.match(ims))
        del model
        train, y = history(old, key)
        score, cut = feedback(index.reconstruct_batch(np.array(train)), y,
                              index.reconstruct_batch(np.array(ids)))
        strong = [bool(r and r[0]["priority"]) for r in hits]
        truth = sample["truth"][key]
        print(key, "reference", counts([bool(r) for r in hits], truth),
              "fusion", counts(fuse_reference(score, cut, strong), truth))


def parts_refs():
    return json.loads((ROOT / "frame_recall_truth.json").read_bytes())["refs"]


def run(index, check_open, metadata_path=None):
    old = parts("frame_recall_truth.json")
    new = parts("frame_retrieval_review.json")
    if index.ntotal != 105830 or index.d != 1152:
        raise ValueError("expected original Mapillary snapshot")
    def vectors(ids):
        return index.reconstruct_batch(np.array(ids, dtype=np.int64))

    for name in new["boundary"]["truth"]:
        ids, y = history(old, name)
        for key in ("query", "boundary"):
            sample = new[key]
            scores, cut = feedback(vectors(ids), y, vectors(sample["ids"]))
            print(key, name, counts(scores >= cut, sample["truth"][name]))
    if metadata_path:
        meta = json.loads(Path(metadata_path).read_bytes())
        if len(meta) != index.ntotal:
            raise ValueError("incompatible metadata")
        for key in ("query", "boundary"):
            print(key)
            reference_matches(index, old, new[key], meta)
    if not check_open:
        return
    import torch
    from transformers import SiglipProcessor, SiglipModel
    model_id = "google/siglip-so400m-patch14-384"
    processor = SiglipProcessor.from_pretrained(model_id, local_files_only=True)
    model = SiglipModel.from_pretrained(model_id, local_files_only=True).eval()
    sample = new["open"]
    background = vectors(range(0, index.ntotal, 10))
    with torch.inference_mode():
        for name, yes, no in QUERIES:
            inputs = processor(text=yes + no, padding="max_length", return_tensors="pt")
            text = torch.nn.functional.normalize(model.get_text_features(**inputs)).numpy()
            scores = semantic_score(vectors(sample["ids"]), text[:len(yes)], text[len(yes):], background)
            print("open", name, counts(scores >= 2.5, sample["truth"][name]))


if __name__ == "__main__":
    import faiss
    parser = argparse.ArgumentParser()
    parser.add_argument("index")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--metadata", help="replay reference matching on original files with GPU")
    args = parser.parse_args()
    run(faiss.read_index(args.index), args.open, args.metadata)
