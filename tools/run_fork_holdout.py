"""Low priority offline replay, checkpointed by package. Never reads target labels."""

import json
from pathlib import Path
import subprocess
import sys
import os


def run(hold, output, stride):
    if stride < 1:
        raise ValueError("stride")
    folders = json.load(open(hold))
    if len(set(folders)) != len(folders):
        raise ValueError("duplicate holdout package")
    output = Path(output)
    output.mkdir(exist_ok=True)
    paths = [Path("rc56/regions.frames"), Path("rc56/train.sha")]
    seen = set(paths[1].read_text().splitlines())
    seen.update(json.loads(s)[1] for s in paths[0].read_text().splitlines())
    for i, folder in enumerate(folders):
        root = Path(folder)
        if root.resolve() != root or not (root / "img_ori").is_dir():
            raise ValueError(f"missing raw directory: {root}")
        single = output / f"{i:03}.json"
        target = single.with_suffix(".jsonl")
        if not single.exists():
            with single.open("x") as f:
                json.dump([folder], f)
        if json.load(single.open()) != [folder]:
            raise ValueError("changed package list")
        seal = Path(str(target) + ".sealed")
        if not seal.exists():
            subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("replay_fork_verifier.py")),
                    "bundle34.pt",
                    "rc56/regions",
                    "rc56/train.sha",
                    str(single),
                    str(target),
                    str(stride),
                    "5-",
                ],
                check=True,
                env=dict(os.environ, CUDA_VISIBLE_DEVICES=""),
            )
        import hashlib

        raw = target.read_bytes()
        meta = json.loads(seal.read_text())
        if (
            meta["digest"] != hashlib.sha256(raw).hexdigest()
            or meta["stride"] != stride
            or meta["frames"] != len(raw.splitlines())
        ):
            raise ValueError("invalid seal")
        for s in raw.splitlines():
            p, digest, _, _ = json.loads(s)
            if Path(p).parent != root / "img_ori" or digest in seen:
                raise ValueError("duplicate or unexpected frame")
            seen.add(digest)
    with (output / "complete.json").open("x") as f:
        json.dump(dict(packages=folders, stride=stride), f)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], int(sys.argv[3]))
