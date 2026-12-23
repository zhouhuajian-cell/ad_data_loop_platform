"""Post-seal route proximity screen. Unknown CRS or absent poses never certify independence."""

import json
from pathlib import Path
import re

import numpy as np
from scipy.spatial import cKDTree
from score_fork_verifier import read_sealed


def package(s):
    row = json.loads(s)
    name = row if isinstance(row, str) else row[0]
    p = Path(
        name.replace(chr(92), "/").replace(
            "//192.168.20.90/Done_data/", "/mnt/done_data/"
        )
    )
    if p.parent.name != "img_ori" or not p.is_absolute():
        raise ValueError("invalid source")
    return p.parent.parent


def track(root):
    for folder in ("pose_opt", "pose_imu"):
        files = list((root / folder).glob("*.txt"))
        if len(files) != 1:
            continue
        path = files[0]
        with path.open(encoding="utf-8-sig") as f:
            first = f.readline()
            f.seek(0)
            points = np.loadtxt(
                f, delimiter="," if "," in first else None, usecols=(1, 2), ndmin=2
            )
        if len(points) < 2 or not np.isfinite(points).all():
            raise ValueError("invalid XY")
        match = re.search(r"EPSG[_-]?(32[67]\d\d)", path.name, re.I)
        return points, match[1] if match else None
    raise FileNotFoundError("no unique pose file")


def audit(holdout, manifests):
    # Reject unscheduled partial reads. No validation pose access before all seals exist.
    if holdout.is_dir():
        expected = json.loads((holdout / "complete.json").read_text())["packages"]
        files = [holdout / f"{i:03}.jsonl" for i in range(len(expected))]
    else:
        expected = None
        files = [holdout]
    roots = set()
    for i, filename in enumerate(files):
        paths = {Path(r[0]).parent.parent for r in read_sealed(str(filename))}
        if expected is not None and paths != {Path(expected[i])}:
            raise ValueError("unexpected package")
        roots.update(paths)
    sources = {package(s) for f in manifests for s in Path(f).read_text().splitlines()}
    if not sources or not roots or {p.name for p in sources} & {p.name for p in roots}:
        raise ValueError("overlap or empty manifest")
    missing = []
    blocks = {}
    for p in sorted(sources):
        try:
            xy, crs = track(p)
        except (OSError, ValueError, UnicodeError):
            missing.append(p.name)
            continue
        blocks.setdefault(crs, []).append(xy)
    print(
        json.dumps(
            dict(
                training=len(sources),
                missing=missing,
                groups={str(k): len(v) for k, v in blocks.items()},
            )
        ),
        flush=True,
    )
    indexes = {k: cKDTree(np.concatenate(v)) for k, v in blocks.items()}
    for p in sorted(roots):
        xy, crs = track(p)
        # Compare unknown coordinate systems conservatively; report separately.
        distances = {
            str(code): tree.query(xy)[0]
            for code, tree in indexes.items()
            if not code or not crs or code == crs
        }
        print(
            json.dumps(
                dict(
                    pack=p.name,
                    crs=crs,
                    samples=len(xy),
                    nearest_m={
                        k: round(float(v.min()), 2) for k, v in distances.items()
                    },
                    within30={k: int((v < 30).sum()) for k, v in distances.items()},
                )
            ),
            flush=True,
        )


if __name__ == "__main__":
    import sys

    audit(Path(sys.argv[1]), sys.argv[2:])
