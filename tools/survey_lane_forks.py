"""Search untrained packs for possible junctions. Selection only, never truth."""

import argparse, json, random
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import torch, cv2
from PIL import Image
from perception_lane_fork import ForkDetector
from validate_lane_raw import package_key, paired_packages


def locate(folder):
    files = sorted(p for p in (folder / "img_ori").glob("*.jpg") if not p.is_symlink())
    return files


def search(args):
    torch.set_num_threads(1)
    cv2.setNumThreads(1)

    def read(p):
        return json.loads(Path(p).read_text())

    exclude = {package_key(p) for fn in args.exclude for p in read(fn)}
    for fn in args.paired:
        exclude.update(paired_packages(fn))
    pool = sorted({Path(p) for p in read(args.pool) if package_key(p) not in exclude})
    random.Random(38).shuffle(pool)
    chosen = pool[: args.limit]
    assert len({package_key(p) for p in chosen}) == len(chosen)
    assert all(
        p.is_absolute()
        and p.resolve() == p
        and not {"seg_lane", "seg_raw", "seg_line"}.intersection(p.parts)
        for p in chosen
    )
    detector = ForkDetector(args.bundle)
    with open(args.output + ".packs", "x") as log:
        json.dump(list(map(str, chosen)), log)
    with open(args.output, "x") as log, ThreadPoolExecutor(2) as executor:
        count = 0
        for root, files in zip(chosen, executor.map(locate, chosen)):
            if not files:
                continue
            if files[0].parent.resolve() != root / "img_ori":
                raise ValueError(root)
            centers = []
            unreadable = 0
            for i in range(0, len(files), args.stride):
                try:
                    with Image.open(files[i]) as im:
                        hits = detector.source_hits(im.convert("RGB"))
                except OSError:
                    unreadable += 1
                    continue
                count += 1
                if any(
                    not h.get("curb_support") and not h.get("curb_contrast")
                    for h in hits
                ):
                    centers.append(i)
            windows = []
            used = set()
            for i in centers:
                a = max(0, min(i - 25, len(files) - 41))
                indices = set(range(a, min(a + 41, len(files))))
                if indices & used:
                    continue
                used.update(indices)
                group = []
                for j in sorted(indices):
                    try:
                        with Image.open(files[j]) as im:
                            hits = detector.match(im.convert("RGB"), str(files[j]))
                    except OSError:
                        unreadable += 1
                        continue
                    group.append([str(files[j]), hits])
                windows.append(group)
            print(
                json.dumps(
                    dict(
                        pack=str(root),
                        probes=len(files[:: args.stride]),
                        unreadable=unreadable,
                        windows=windows,
                    )
                ),
                file=log,
                flush=True,
            )
            print(
                count,
                root.name,
                len(windows),
                sum(bool(h) for g in windows for p, h in g),
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pool")
    parser.add_argument("bundle")
    parser.add_argument("output")
    parser.add_argument("--exclude", action="append", required=True)
    parser.add_argument("--paired", action="append", required=True)
    parser.add_argument("--limit", type=int, default=180)
    parser.add_argument("--stride", type=int, default=15)
    search(parser.parse_args())
