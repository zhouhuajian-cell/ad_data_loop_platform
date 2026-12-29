"""Receive only the verified annotation tasks. Build an offline, suggestion-free labeling folder."""
import argparse
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

import cv2
import numpy as np

if __package__:
    from . import tsr_p2_source as src
else:
    import tsr_p2_source as src

CODE = Path(__file__).resolve().parent
TAXONOMY = CODE.parent / "configs/tsr/taxonomy_35.json"
TEMPLATE = CODE / "tsr_p2_label/index.html"
FIELDS = {"frame_id", "path_sha256", "source_job", "camera", "width", "height", "timestamp_ms"}


def tasks(package):
    rows = []
    for fid, rec in sorted(src.records(package, full=False).items()):
        f = rec["frame"]
        rows.append(dict({k: f[k] for k in FIELDS - {"path_sha256"}},
                         path_sha256=src.digest(f["path"].encode())))
    src.require(src.digest(src.package._json(rows)) == src.TASK_PIN, "unbound task set")
    return rows


def verify_image(raw, row):
    from io import BytesIO
    from PIL import Image
    src.require(src.digest(raw) == row["frame_id"] and raw.startswith(b"\xff\xd8\xff")
                and raw.endswith(b"\xff\xd9"), "unexpected source JPEG")
    with Image.open(BytesIO(raw)) as original:
        src.require(original.getexif().get(274, 1) == 1, "unexpected EXIF orientation")
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)
    src.require(image is not None and image.shape[:2] == (row["height"], row["width"]),
                "unreadable original")


def receive(root, rows):
    """A fixed SSH source and a file allowlist. Never extract a tar path directly."""
    images = root / "images"
    images.mkdir(exist_ok=True)
    src.require(not images.is_symlink() and images.resolve().parent == root.resolve(), "linked images")
    known = {row["frame_id"] + ".jpg": row for row in rows}
    remaining = set(known)
    for path in images.iterdir():
        src.require(path.name in remaining and not path.is_symlink() and path.is_file(),
                    "foreign task files")
        verify_image(path.read_bytes(), known[path.name])
        remaining.remove(path.name)
    if not remaining:
        return
    request = sorted(name[:-4] + ".image" for name in remaining)
    command = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
               "-o", "ServerAliveInterval=15", "root@10.2.248.34",
               "tar -C " + src.TASKS.as_posix() + " -cf - --null --verbatim-files-from -T -"]
    with tempfile.TemporaryFile() as entries:
        entries.write(b"".join(name.encode("ascii") + b"\0" for name in request))
        entries.seek(0)
        with subprocess.Popen(command, stdin=entries, stdout=subprocess.PIPE) as ssh:
            try:
                with tarfile.open(fileobj=ssh.stdout, mode="r|") as archive:
                    for item in archive:
                        name = item.name[:-6] + ".jpg"
                        src.require(item.name.endswith(".image") and name in remaining and item.isfile()
                                    and 0 < item.size < 16 * 1024 * 1024, "unexpected archive member")
                        raw = archive.extractfile(item).read()
                        verify_image(raw, known[name])
                        with (images / name).open("xb") as out:
                            out.write(raw)
                        remaining.remove(name)
                        if len(remaining) % 100 == 0:
                            print("Originals left", len(remaining), flush=True)
                ssh.stdout.read()
            finally:
                ssh.stdout.close()
            src.require(ssh.wait() == 0 and not remaining, "incomplete transfer")


def build(directory, package, fetch=False, images_only=False):
    root = directory.absolute()
    src.require(not root.is_symlink() and root.resolve() == root and root != package.resolve(),
                "separate labeling directory required")
    root.mkdir(parents=True, exist_ok=True)
    rows = tasks(package)
    if fetch:
        receive(root, rows)
    images = root / "images"
    src.require(not images.is_symlink() and images.is_dir() and
                {p.name for p in images.iterdir()} == {r["frame_id"] + ".jpg" for r in rows}, "inventory")
    for row in rows:
        verify_image(src.checked(images / (row["frame_id"] + ".jpg"), row["frame_id"]), row)
    src.put(root / "frames.json", rows)
    if images_only:
        print("verified original frames", len(rows))
        return
    options = dict(frames=rows, taxonomy=src.read(TAXONOMY), dataset=src.TASK_PIN)
    template = TEMPLATE.read_text(encoding="utf-8-sig")
    src.require(template.count("__TSR_P2_INPUT__") == 1, "missing offline template")
    content = src.package._json(options).decode("utf-8").replace("<", "\\u003c")
    page = template.replace("__TSR_P2_INPUT__", content).encode("utf-8")
    path = root / "index.html"
    if path.exists():
        src.checked(path, src.digest(page))
    else:
        with path.open("xb") as file:
            file.write(page)
    print("verified", len(rows), "source frames, page", src.file_sha(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--images-only", action="store_true")
    args = parser.parse_args()
    build(args.directory, args.package, args.fetch, args.images_only)
