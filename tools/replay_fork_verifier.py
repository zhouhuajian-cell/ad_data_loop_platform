"""Freeze single-image candidates and all ablations before reading surveyed labels."""

import hashlib
import io
import json
from pathlib import Path
import sys
import numpy as np
import cv2
import torch
from PIL import Image
from lane_fork_verifier import features, margin
from perception_lane_fork import ForkDetector


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(bundle, prefix, hashfile, hold, out, stride, variant=""):
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    direct = variant == "direct"
    if not direct:
        detector = ForkDetector(bundle)
    roots = list(map(Path, json.load(open(hold))))
    hashes = Path(hashfile).read_text().splitlines()
    if len(hashes) != sum(
        len(Path(f).read_text().splitlines())
        for f in (bundle + ".jsonl", "bt21.pt.jsonl")
    ):
        raise ValueError("incomplete base manifest")
    seen = set(hashes)
    training = list(map(json.loads, open(prefix + ".frames")))
    seen.update(r[1] for r in training)
    paths = [bundle + ".jsonl", "bt21.pt.jsonl"]
    blocked = {
        Path(json.loads(s).replace(chr(92), "/")).parts[-4]
        for f in paths
        for s in open(f)
    }
    blocked.update(Path(r[0]).parts[-4] for r in training)
    if (
        not roots
        or stride < 1
        or any(p.parent.name in blocked or p.resolve() != p for p in roots)
    ):
        raise ValueError("invalid holdout")
    if direct:
        from fork_heatmap import infer, load_model

        weights = [prefix + "-" + init + ".pt" for init in ("scratch", "transfer")]
        models = [load_model(f) for f in weights]
    else:
        weights = [prefix + variant + str(i) + ".npy" for i in range(3)]
        models = [np.load(f, allow_pickle=False) for f in weights]
    signatures = {
        p: sha(p)
        for p in [bundle, *weights, hashfile, prefix + ".frames", hold, *paths]
    }
    dirs = {p / "img_ori" for p in roots}

    def guard(event, args):
        if event not in ("open", "os.listdir", "os.scandir") or not args:
            return
        p = Path(str(args[0]))
        if Path("/mnt") in p.parents:
            if (
                event == "open"
                and p.parent in dirs
                and p.suffix == ".jpg"
                and args[1] == "r"
            ):
                return
            if event == "os.scandir" and p in dirs:
                return
            raise PermissionError(p)

    sys.addaudithook(guard)
    count = 0
    with open(out, "x") as log:
        for root in roots:
            files = sorted((root / "img_ori").glob("*.jpg"))[::stride]
            if not files:
                raise ValueError("missing images")
            for path in files:
                if path.resolve() != path:
                    raise ValueError("alias")
                with open(path, "rb") as stream:
                    raw = stream.read()
                digest = hashlib.sha256(raw).hexdigest()
                if digest in seen:
                    raise ValueError("duplicate frame")
                seen.add(digest)
                if direct:
                    im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
                    size = im.shape[::-1]
                    hits = list(infer(models, im))
                else:
                    im = Image.open(io.BytesIO(raw)).convert("RGB")
                    size = im.size
                    hits = detector.match_batch([im], include_geometry=True)[0]
                    for h in hits:
                        parts = features(np.asarray(im.convert("L")), h)
                        h["margins"] = [
                            margin(parts, w, i) for i, w in enumerate(models)
                        ]
                print(json.dumps([str(path), digest, size, hits]), file=log)
                count += 1
            log.flush()
            print(root.name, count)
    with open(out + ".sealed", "x") as f:
        json.dump(
            dict(
                digest=sha(out),
                frames=count,
                stride=stride,
                files=signatures,
                variant=variant,
            ),
            f,
        )


if __name__ == "__main__":
    run(*sys.argv[1:6], int(sys.argv[6]), *sys.argv[7:])
