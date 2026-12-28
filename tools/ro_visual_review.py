"""Anonymous visual review of primary source crops."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import subprocess


def primary(rows):
    selected = [r for r in rows if r["primary"] is True]
    if len({r["index"] for r in selected}) != len(selected):
        raise ValueError("duplicate index")
    return selected


def render(items, out):
    from PIL import Image, ImageDraw
    sheet = Image.new("RGB", (900, 870), "#333333")
    draw = ImageDraw.Draw(sheet)
    for i, (path, digest, box) in enumerate(items):
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("source hash mismatch")
        a, b, c, d = box
        side = round(max(c-a, d-b)*1.45)
        x, y = (a+c-side)//2, (b+d-side)//2
        with Image.open(io.BytesIO(raw)) as im:
            crop = im.crop((x, y, x+side, y+side)).resize((140, 140), Image.BICUBIC)
        k = i % 30
        left, top = k % 6 * 150, k // 6 * 174
        sheet.paste(crop, (left, top))
        draw.text((left+60, top+143), str(i+1), fill="white")
        if k == 29 or i == len(items)-1:
            data = io.BytesIO()
            sheet.save(data, "PNG")
            out.write(len(data.getvalue()).to_bytes(4, "big"))
            out.write(data.getvalue())
            sheet.paste("#333333", (0, 0, *sheet.size))


def sheets(rows, directory):
    import inspect
    items = [(r["path"], r["sha"], r["box"]) for r in rows]
    script = ("import sys, hashlib, io, json\nfrom pathlib import Path\n"
              + inspect.getsource(render)
              + f"\nrender(json.loads({json.dumps(json.dumps(items))}), sys.stdout.buffer)")
    data = subprocess.check_output(
        ["ssh", "-T", "root@10.2.248.34", "/opt/ad_mining/venv/bin/python", "-B"],
        input=script.encode("ascii"))
    stream = io.BytesIO(data)
    for i in range((len(items)+29)//30):
        size = int.from_bytes(stream.read(4), "big")
        png = stream.read(size)
        if not size or len(png) != size:
            raise ValueError("missing sheet")
        with (directory / f"{i+1}.png").open("xb") as f:
            f.write(png)


def classify(rows, notes):
    codes = notes.split()
    if len(codes) != len(rows):
        raise ValueError("wrong count")
    result = []
    for r, code in zip(rows, codes):
        shape, face, occ = code
        item = {key: r[key] for key in ("index", "sha", "box")}
        item.update(shape=dict(c="circle", s="square", t="triangle",
                               o="other", u="uncertain")[shape],
                    frontal={"f": True, "n": False, "?": None}[face],
                    occlusion_suspected={"y": True, "n": False, "?": None}[occ],
                    reviewer="AI")
        result.append(item)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--finish", action="store_true")
    args = parser.parse_args()
    rows = primary(json.loads(args.manifest.read_text(encoding="utf-8-sig")))
    if not args.finish:
        sheets(rows, args.directory)
        return
    result = classify(rows, (args.directory / "notes.txt").read_text())
    with args.manifest.with_name("visual.json").open("x", encoding="utf8") as f:
        json.dump(result, f)
    print(Counter((v["shape"], r["shape"]) for v, r in zip(result, rows)))


if __name__ == "__main__":
    main()
