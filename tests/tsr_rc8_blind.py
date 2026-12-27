"""Blind-review boards from the frozen pool; no detector output or inferred classes."""
from pathlib import Path
import argparse
import json
import io
from PIL import Image, ImageDraw
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_rc8_gt import new_dir

POOL = "70c1ac95a2f7c8d069c09bb981786b933ce2c249b8df439bee510365cfd8c653"


def frames(base, split):
    manifest = json.loads(checked(base, "frozen1/frozen.json", POOL))
    rows = checked(base, "frozen1/"+split+".jsonl", manifest[split]["sha"])
    for ln in rows.splitlines():
        row = json.loads(ln)
        if row["split"] != split:
            raise ValueError("wrong split")
        yield row


def boards(base, out, split, width=640, cols=2, rows=4, grid=True):
    group = {}
    for entry in frames(base, split):
        group.setdefault(entry["country"], []).append(entry)
    h = width*9//16
    batches = {}
    for cc, entries in group.items():
        for k in range(0, len(entries), cols*rows):
            items = entries[k:k+cols*rows]
            sheet = Image.new("RGB", (width*cols, (h+18)*((len(items)+cols-1)//cols)))
            name = cc+str(k)
            batches[name] = []
            for i, item in enumerate(items):
                x = (i%cols)*width
                y = (i//cols)*(h+18)
                with Image.open(io.BytesIO(checked(base, item["path"], item["sha"]))) as im:
                    if im.size != (1920,1080):
                        raise ValueError("bad geometry")
                    view = im.resize((width,h),Image.LANCZOS)
                if view.convert("L").resize((1,1)).getpixel((0,0)) < 65:
                    view = view.point([round(255*(p/255)**.65) for p in range(256)]*3)
                sheet.paste(view,(x,y+18))
                d = ImageDraw.Draw(sheet,"RGBA")
                d.text((x+2,y+2),item["name"],fill="yellow")
                if grid:
                    for a in range(50,width,50):
                        d.text((x+a-7,y+2),str(a),fill="white")
                        d.line((x+a,y+18,x+a,y+17+h),fill=(255,255,0,42))
                    for b in range(50,h,50):
                        d.text((x,y+13+b),str(b),fill="yellow")
                        d.line((x,y+18+b,x+width-1,y+18+b),fill=(255,255,0,42))
                batches[name].append(item["sha"])
            sheet.save(out/(name+".jpg"),quality=93)
    (out/"mapping.json").write_text(json.dumps(batches))
    print("boards",len(batches))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("split",choices=("train","test"))
    a=p.parse_args()
    base=local_root(Path.cwd())
    boards(base,new_dir(a.out),a.split)
