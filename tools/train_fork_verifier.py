"""Development ablations on reviewed candidate regions, never frame-wide negatives."""

from pathlib import Path
import json
import hashlib
from collections import Counter

import cv2
import numpy as np
from lane_fork_verifier import features, fit, margin


def examples(base):
    for filename in sorted((base / "full44").glob("*.log")):
        for row in map(json.loads, open(filename)):
            if "path" not in row:
                continue
            vehicle = Path(row["path"]).parts[-5]
            yield row, -1, filename.stem, vehicle == "02_HS5-001"
    for name in ("user", "bt"):
        for row in map(json.loads, open(base / "rc56" / (name + ".jsonl"))):
            if not row["hits"]:
                continue
            h = row["hits"][0]
            if name == "user":
                if (
                    row["window"] != 1
                    or not 57 <= row["frame"] <= 70
                    or h["direction"] != "right"
                ):
                    continue
            else:
                x, y, r, b = h["box"]
                u, v = row["uv"]
                if (
                    row["window"] not in (2, 3, 4, 5)
                    or not x <= u <= r
                    or not y <= v <= b
                    or h["direction"] != row["side"]
                ):
                    continue
            yield row, 1, name + str(row["window"]), True
    # Only development checks. Historical truth intervals don't certify a junction location.
    for num in (18, 19, 20):
        truth = json.load(open(base / f"truth{num}.json"))
        for row in map(json.loads, open(base / f"reg44_{num}.log")):
            if "path" not in row:
                continue
            for w, a, b, side in truth:
                if (
                    w == row["window"]
                    and a <= row["frame"] <= b
                    and row["hits"][0]["direction"] == side
                ):
                    yield row, 1, f"legacy{num}-{w}", False


def run(base, prefix):
    cv2.setNumThreads(1)
    train, dev = [], []
    seen = set()
    with open(prefix + ".frames", "x") as log:
        for row, y, key, learning in examples(base):
            path = Path(row["path"])
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest in seen or len(row["hits"]) != 1:
                raise ValueError("duplicate or ambiguous target")
            seen.add(digest)
            im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
            hit = row["hits"][0]
            (train if learning else dev).append((features(im, hit), y, key))
            print(
                json.dumps(
                    [str(path), digest, hit["box"], hit["direction"], y, key, learning]
                ),
                file=log,
            )
    for group in train, dev:
        print(Counter(k for _, _, k in group))
    for mode in range(3):
        weights = fit(train, mode)
        with open(prefix + str(mode) + ".npy", "xb") as f:
            np.save(f, weights)
        for group in train, dev:
            print(
                mode,
                "accepted",
                Counter(k for z, y, k in group if margin(z, weights, mode) >= 0),
            )


if __name__ == "__main__":
    import sys

    run(Path(sys.argv[1]), sys.argv[2])
