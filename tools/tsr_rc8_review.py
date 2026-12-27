"""Contact sheets for training-only negative selection. Empty XML and detector silence are NOT labels."""
import argparse
from collections import defaultdict, Counter
from pathlib import Path
import json
import io
import math

from PIL import Image, ImageDraw
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import COUNTRIES, PINS, checked
from tsr_rc4_full import encode
from tsr_rc8_gt import VERSION, QUARANTINE, new_dir, intersects
from tsr_mining import iou

REAL = "8a6c5efaf8111c654d0b8633678c880ead61605ec937e16c41e7017982ce4a31"
TRAIN = "86895641bc32bddff9d36128377b7f7d59edb0326d712bd2122ace3b9c154ad2"
TEST = "d7344632a6f7c6dcd189584327e35cfaf89c7d1e2826812148c81414e672e4a8"
POOL = "70c1ac95a2f7c8d069c09bb981786b933ce2c249b8df439bee510365cfd8c653"


def road(base, role):
    pin = TRAIN if role == "train" else TEST
    data = checked(base, "frozen1/"+role+".jsonl", pin)
    return list(map(json.loads, data.splitlines()))


def historical(v, w):
    xml = json.loads(checked(v, "overseas_quarantine.json", QUARANTINE))
    selected = json.loads(checked(v, "sources.json", PINS["sources.json"]))["selected"]
    groups = {Path(r["path"]).parent for r in selected.values() if r["split"]=="train"}
    reserved = {Path(r["path"]).parent for r in selected.values() if r["split"]=="val"}
    if groups & reserved:
        raise ValueError("cross-split capture group")
    for path, xsha, sha in map(json.loads, checked(v, "copies.jsonl", PINS["copies.jsonl"]).splitlines()):
        jpg = Path(path).with_suffix(".jpg")
        if jpg.parent in groups and xml.get(str(jpg)) == "unverified_empty" and sha not in selected:
            yield dict(country=jpg.parts[1], sha=sha, path=str(v/"raw"/jpg), split="train",
                       kind="empty_xml", source=str(jpg))
    previous = json.loads(checked(w, "real-training.json", REAL))
    for r in previous:
        if (r["origin"] in ("BR","TH") and r["split"]=="train" and r["visual_review"]
                and r["label"] in ("ad","rear","junk")):
            yield dict(country=r["origin"], sha=r["sha"], path=str(w/r["file"]), split="train",
                       kind=r["label"], box=r["box"], source=r["source"])


def mined(base, experiments):
    source = {r["sha"]:r for r in road(base,"train")}
    seen = set()
    for exp in experiments:
        folder = local_root(base/exp)
        folder.relative_to(base)
        meta = json.loads((folder/"complete.json").read_bytes())
        if not meta["training_only"]:
            raise ValueError("unknown split")
        for r in map(json.loads, checked(folder,"mined.jsonl",meta["data"]).splitlines()):
            orig = source[r["sha"]]
            if (r["sha"] in seen or r["split"]!="train" or any(r[k]!=v for k,v in orig.items() if k!="name")):
                raise ValueError("training provenance")
            seen.add(r["sha"])
            yield r


def context(box, shape, width=480):
    x, y, u, b = box
    W, H = shape
    target = max(width, (u-x)*2.0, (b-y)*2.8)
    w, h = min(W, math.ceil(target)), min(H, math.ceil(target*.60))
    l = max(0, min(W-w, round((u+x-w)/2)))
    t = max(0, min(H-h, round((b+y-h)/2)))
    return l, t, l+w, t+h


def proposed(rows, detail):
    """A negative scene always needs a second, whole-view decision."""
    for r in rows:
        if not detail:
            yield r
            continue
        if "box" in r:
            yield dict(r, window=True)
            continue
        if "proposals" not in r:
            continue
        cand = sorted(r["proposals"],key=lambda p:-max(p["scores"].values()))
        if not cand:
            yield dict(r, kind="no_proposals")
            continue
        # Highest-scoring isolated objects are worth checking as contextual negatives.
        safe = []
        for box in cand:
            x, y, u, b = box["box"]
            if min(u-x,b-y) < 12:
                continue
            region = context(box["box"], (1920,1080))
            if any(intersects(region,p["box"]) and iou(box["box"],p["box"])<.25 for p in cand):
                continue
            safe.append(box)
        if safe:
            yield dict(r, kind="isolated", box=safe[0]["box"], window=True)


def load_image(r, roots):
    src = Path(r["path"]).resolve(strict=True)
    root = next(folder for folder in roots if folder in src.parents)
    raw = checked(root, src, r["sha"])
    return Image.open(io.BytesIO(raw)).convert("RGB")


def prepare(base, v, w, out, mode, runs):
    blocked = {r["sha"] for r in road(base,"test")}
    blocked.update(r["sha"] for rs in json.loads(checked(v,"holdout-all/test.json",
                    PINS["holdout-all/test.json"])).values() for r in rs)
    rows = mined(base,runs) if runs else historical(v,w)
    columns, n, width, h = (12, 144, 100, 100) if mode=="chip" else (3, 18, 464, 278)
    index = []
    seen = set()
    by_country = Counter()
    sheet = None

    def add(row, img):
        nonlocal sheet
        i = len(index)
        if i%n == 0:
            if sheet is not None:
                sheet.save(out/("%04d.jpg"%(i-n)),quality=93)
            sheet = Image.new("RGB",(columns*width,(h+16)*(n//columns)))
        if img.convert("L").resize((1,1)).getpixel((0,0)) < 58:
            img = img.point([round(255*(x/255)**.68) for x in range(256)]*3)
        if mode=="chip":
            img = img.resize((width-2,h))
        else:
            img.thumbnail((width-2,h),Image.LANCZOS)
        x, y = i%columns*width, (i%n)//columns*(h+16)
        sheet.paste(img,(x,y+16))
        ImageDraw.Draw(sheet).text((x+2,y+1),str(i)+" "+row["country"],fill="yellow")
        index.append(dict(row,index=i))
        by_country[row["country"]] += 1

    for r in proposed(rows, mode=="context"):
        if r["country"] not in COUNTRIES or r["split"]!="train" or r["sha"] in blocked:
            raise ValueError("test or invalid region")
        if mode=="empty" and r.get("kind")!="empty_xml":
            continue
        if mode=="scene" and r.get("kind")=="empty_xml":
            continue
        image = load_image(r,(v,w,base))
        rec = {k:r[k] for k in ("country","path","source","sha","split")}
        if mode=="chip":
            for hit in sorted(r["proposals"], key=lambda h: tuple(h["box"])):
                x, y, u, b = hit["box"]
                dx, dy = (u-x)*.29, (b-y)*.29
                add(dict(rec,box=hit["box"],kind="proposal"),
                    image.crop((x-dx,y-dy,u+dx,b+dy)))
            continue
        rect = context(r["box"],image.size) if r.get("window") else (0,0,*image.size)
        if (r["sha"],rect) in seen:
            continue
        seen.add((r["sha"],rect))
        add(dict(rec,rect=rect,kind=r.get("kind","road"),full=rect==(0,0,*image.size)), image.crop(rect))
    if sheet:
        sheet.save(out/("%04d.jpg"%((len(index)-1)//n*n)),quality=93)
    (out/"mapping.json").write_bytes(encode(index))
    locked = dict(version=VERSION,mode=mode,training_only=True,counts=by_country,
                  records=digest(out/"mapping.json"),size=len(index))
    (out/"frozen.json").write_bytes(encode(locked))
    print(locked)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v","w","out"):
        p.add_argument(k,type=Path)
    p.add_argument("mode",choices=("empty","context","scene","chip"))
    p.add_argument("runs", nargs="*")
    a=p.parse_args()
    prepare(local_root(Path.cwd()),local_root(a.v),local_root(a.w),new_dir(a.out),a.mode,a.runs)
