"""CPU-only masked square review. Run as a script with the manifest directory."""

import base64
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
import sys
import tempfile

NAMES = ["ro_road_sign_" + s + ".png" for s in ("f06", "f13", "f27", "p17", "p49")]


def crops(rows, names):
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    sys.path.insert(0, "/opt/ue5_synth/tools")
    root = Path("/data/tsr_library_v2/RO").resolve(strict=True)
    assets = [
        cv2.imread(str(material_path(root, n)), cv2.IMREAD_UNCHANGED) for n in names
    ]

    def png(im):
        return base64.b64encode(cv2.imencode(".png", im)[1]).decode()

    pairs = []
    for row in rows:
        raw = Path(row["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha"]:
            raise ValueError("source SHA")
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        box = row["box"]
        cv2.setRNGSeed(1229)
        np.random.seed(1229)
        encoded = trial(im, box, neighbors(row, box), "square", assets[0], True)
        final = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        x, y, r, b = box
        pad = max(14, max(r - x, b - y) // 2)
        region = np.s_[max(0, y - pad) : b + pad, max(0, x - pad) : r + pad]
        pairs.append(
            [hashlib.sha256(encoded).hexdigest(), png(im[region]), png(final[region])]
        )
    print(json.dumps([[png(a) for a in assets], pairs]), file=sys.__stdout__)


def fetch(rows):
    import ro_jpeg_model as ref

    # Reuse path order, isolation and exact protected encoder without loading QC.
    source = inspect.getsource
    trial = (
        source(ref.trial)
        .split("    final = cv2.imdecode")[0]
        .replace("    from tsr_engine import check_frame", "")
    )
    setup = source(ref.run).split("    from tsr_rc8_forward")[0]
    wrapper = source(ref.remote).split("            run(json.load")[0]
    src = (
        "import os,sys,json,hashlib,tempfile,base64\nfrom pathlib import Path\nfrom contextlib import redirect_stdout\nos.environ['CUDA_VISIBLE_DEVICES']=''\nROOT=Path("
        + repr(str(ref.ROOT).replace(chr(92), "/"))
        + ")\n"
        + source(ref.neighbors)
        + source(ref.material_path)
        + trial
        + "    return encoded\n"
        + source(crops)
        + setup
        + "    crops(rows,platform)\n"
        + wrapper
        + "            run(json.load(sys.stdin),platform)\nremote("
        + repr(NAMES)
        + ")\n"
    ).encode()
    cmd = f"/opt/ad_mining/venv/bin/python -B -c 'import sys;exec(sys.stdin.buffer.read({len(src)}))'"
    return json.loads(
        subprocess.check_output(
            ["ssh", "root@10.2.248.34", cmd], input=src + json.dumps(rows).encode()
        )
    )


def sheets(folder, assets, pairs):
    from PIL import Image, ImageDraw
    import io

    def tile(data, size):
        im = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGBA")
        factor = size / max(im.size)
        im = im.resize(
            tuple(round(i * factor) for i in im.size), Image.Resampling.BILINEAR
        )
        bg = Image.new("RGB", (size, size), "gray")
        bg.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
        return bg

    board = Image.new("RGB", (900, 180))
    for i, a in enumerate(assets):
        board.paste(tile(a, 180), (180 * i, 0))
    board.save(folder / "assets.png")
    for start in range(0, len(pairs), 10):
        board = Image.new("RGB", (880, 1050))
        for j, (_, a, b) in enumerate(pairs[start : start + 10]):
            x, y = j % 2 * 440, j // 2 * 210
            ImageDraw.Draw(board).text((x, y + 90), str(start + j + 1), fill="white")
            for k, data in enumerate([a, b]):
                board.paste(tile(data, 204), (x + 20 + k * 206, y))
        board.save(folder / f"{start}.png")


def targets(directory):
    return [
        {k: r[k] for k in ("index", "sha", "path", "box", "all_boxes")}
        for r in json.loads((directory / "replay570.json").read_bytes())
        if r["primary"] and r["shape"] == "square"
    ]


# Frozen in replay order before reading outcome fields. Grade, fit, rim,
# old graphic, adjacent sign, visibility, observation.
READS = """D warped ? ? - broken top edge stepped and text fragmented
C aligned no no - soft centered on post
C aligned no no - soft covers roundabout
C aligned no no - soft lower edge tracks post
U uncertain ? ? - broken pale left band and blotchy lettering
C enlarged no no - soft extends past green face
D warped ? ? - broken right edge cut inward
C enlarged no no - soft top extends above green panel
C enlarged no no - soft centered over merge arrows
C enlarged no no - clear legible and post centered
C aligned no no - soft blurred but continuous outline
D warped ? ? clean broken rippled top and lower border beside green sign
C aligned no no - soft chevron covered
U uncertain ? ? - broken light vertical streak splits red panel
C aligned no no - soft even coverage
C enlarged no no - soft overhang above post
C enlarged no no - soft continuous frame
U uncertain ? ? clean broken ragged bottom touches round sign
C enlarged no no - soft dark but continuous
U uncertain ? ? - broken dark right rim and uneven top
D warped no no - broken severely stretched bands and bowed text
D warped ? ? - broken stepped sides and sloping title
C aligned no no - soft dark but centered
C aligned no no - soft follows slight tilt
C aligned no no - clear spans two supports
U uncertain ? ? - broken thick white right strip and dark base
U uncertain no no - broken fragmented lettering but straight sides
D warped yes ? - broken notch at left and yellow top and base
D warped yes ? - broken exposed yellow lower corners
U uncertain ? ? - broken left border steps inward
U uncertain no no - broken fragmented lower text
U uncertain ? ? - broken irregular right outline and black base
U uncertain ? ? - soft wide white left band and black bottom
U uncertain ? ? - broken washed out and scalloped lower edge
D warped yes ? - broken protruding left patch and yellow lower rim
U uncertain ? ? - soft bottom bulge and dark right strip
C aligned no no - soft hazy but coherent panel
U uncertain ? ? - soft thin yellow at lower left
U uncertain ? ? - broken bleached corners and asymmetric bottom
D warped no no - broken pinched waist and expanded base
D warped ? ? - broken severe left notch and divided red panel
C aligned no no - soft small but straight
D warped no ? clean broken folded red stripe and wavy bottom
U uncertain ? ? clean soft black base above triangle
C aligned no no - soft low light but continuous
D warped ? ? - soft white protrusion at left and uneven top
D warped yes ? - broken yellow right notch and split red band
C aligned no no - soft horizontal post preserved
C enlarged no no - soft centered over both posts
C enlarged no no - soft clear separation from vertical poles""".splitlines()


def join(rows, pairs, checks, reads):
    def key(r, asset):
        return (r["index"], r["sha"], tuple(r["box"]), asset)

    expected = {key(r, a) for r in rows for a in NAMES}
    indices = {r["index"] for r in rows}
    lookup = {}
    for c in checks:
        if c["index"] not in indices:
            continue
        k = key(c, c["asset"])
        if k in lookup or c["shape"] != "square" or c["stage"] != "jpeg":
            raise ValueError("invalid check")
        lookup[k] = c
    if lookup.keys() != expected or len(indices) != len(rows):
        raise ValueError("identity mismatch")
    result = []
    for i, (r, p, read) in enumerate(zip(rows, pairs, reads, strict=True), 1):
        c = lookup[key(r, NAMES[0])]
        if c["jpeg_sha"] != p[0]:
            raise ValueError(f"JPEG mismatch at {i}")
        grade, fit, rim, old, neighbor, visibility, note = read.split(" ", 6)
        result.append(
            dict(
                pair=i,
                index=r["index"],
                sha=r["sha"],
                box=r["box"],
                asset=NAMES[0],
                jpeg_sha=p[0],
                front="apparent",
                fit=fit,
                rim=rim,
                old_graphic=old,
                neighbor=neighbor,
                visibility=visibility,
                grade=grade,
                note=note,
                qc={
                    k: c[k]
                    for k in (
                        "pixel",
                        "status",
                        "reason",
                        "rc10m",
                        "joint",
                        "conf",
                        "iou",
                    )
                },
            )
        )
    return result


def main(directory, preview):
    rows = targets(directory)
    if (
        hashlib.sha256(json.dumps(rows).encode()).hexdigest()
        != "cb4015e59c4e294749157d9f3194a75324cf676557eebd0cab5d5225b3c187dd"
    ):
        raise ValueError("review order or source changed")
    assets, pairs = fetch(rows)
    digest = hashlib.sha256("".join(p[0] for p in pairs).encode()).hexdigest()
    if digest != "f7d5ad5398325568f9c676cb052de866f70cb70df1fdfd6926fe9dd9066904d0":
        raise ValueError("reviewed JPEG set changed")
    if preview:
        with tempfile.TemporaryDirectory(prefix="square-review-") as tmp:
            sheets(Path(tmp), assets, pairs)
            input(f"Review {tmp}, then Enter to clean up.")
        return
    result = join(
        rows, pairs, json.loads((directory / "multi-platform.json").read_bytes()), READS
    )
    with (directory / "square-visual.json").open("x", encoding="utf8") as out:
        json.dump(result, out, indent=2)


if __name__ == "__main__":
    main(Path(sys.argv[1]), "--preview" in sys.argv)
