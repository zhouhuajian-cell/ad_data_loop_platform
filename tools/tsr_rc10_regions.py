"""Review-only crops from previously isolated five-car train groups. No pseudo-negatives."""
import sys
import io
import json
from collections import Counter,defaultdict
from pathlib import Path
from PIL import Image,ImageDraw
from tsr_rc10_scope import B,HOME,VERSION,DATA,local,require,held,checked,new_dir,encode,digest
from tsr_rc8_review import mined
from tsr_rc8_gt import intersects,pad
from tsr_mining import iou

def area(b):
    return (b[2]-b[0])*(b[3]-b[1])


def crop_rect(b,factor,minimum):
    x,y,r,t=b
    w=min(1920,max(minimum,round((r-x)*factor),round((t-y)*factor*1.5)))
    h=min(1080,max(round(w*.67),round((t-y)*factor)))
    l=max(0,min(1920-w,(x+r-w)//2))
    u=max(0,min(1080-h,(y+t-h)//2))
    return [l,u,l+w,u+h]


def clean(rect,positive):
    return not any(intersects(rect,pad(a,6)) for a in positive)


def build():
    info=json.loads(checked(B/"dataset01","ready.json",DATA))
    blocked=held()
    review=defaultdict(list)
    for r in map(json.loads,checked(B/"dataset01","review.jsonl",info["reviews"]).splitlines()):
        review[r["sha"]].append(r)
    used=defaultdict(list)
    for r in map(json.loads,checked(B/"dataset01","negative.jsonl",info["negative"]).splitlines()):
        used[r["sha"]].append(r["rect"])
    seen=set()
    for item in mined(B,["mine1","mine2","mine3","mine4"]):
        k=item["sha"]
        require(k not in seen and item["margin_s"]>=120 and item["country"]!="RO","source reuse")
        seen.add(k)
        if k in blocked:
            continue
        origin=Path(item["source"])
        require(str(origin).startswith("/mnt/logs_new/") and "2m" in str(origin).lower(),"unknown vehicle")
        common=dict(sha=k,source=item["source"],path=item["path"],country=item["country"],vehicle=origin.parts[3],split="train")
        regions=review[k]
        pos=[r["box"] for r in regions if r["decision"]=="front"]
        proposals=sorted(item["proposals"],key=lambda t:-max(t["scores"].values()))
        unmarked=[t["box"] for t in proposals if not any(iou(t["box"],r["box"])>.45 for r in regions)]
        for rect in unmarked:
            if clean(rect,pos) and area(rect)>90:
                yield dict(common,kind="candidate",box=rect,rect=crop_rect(rect,2,55))
        for r in regions:
            if r["decision"]=="front":
                continue
            box=r["box"]
            for factor,minimum in ((5,360),(3,245),(1.5,120)):
                rect=crop_rect(box,factor,minimum)
                if clean(rect,pos+unmarked) and not any(iou(rect,a)>.69 for a in used[k]):
                    yield dict(common,kind="context",box=box,rect=rect,prior=r["decision"])
                    used[k].append(rect)
                    break
        # A lower frame often contains vehicle logos, reflections and large road textures.
        for rect in ([0,675,1920,1080],[0,695,960,1080],[960,695,1920,1080]):
            if clean(rect,pos+unmarked) and not any(iou(rect,a)>.65 for a in used[k]):
                yield dict(common,kind="road",rect=rect)
                break


def boards(out):
    rows=list(build())
    require(len({r["vehicle"] for r in rows})==5,"missing car")
    rows.sort(key=lambda r:(r["kind"],r["sha"]))
    last=None
    for i,r in enumerate(rows):
        if last!=r["sha"]:
            im=Image.open(io.BytesIO(checked(B,Path(r["path"]),r["sha"]))).convert("RGB")
            require(im.size==(1920,1080),"not 2M")
            last=r["sha"]
        if i%80==0:
            sheet=Image.new("RGB",(1400,880),"#101621")
            draw=ImageDraw.Draw(sheet)
        x=i%10*140;y=i%80//10*110
        crop=im.crop(r["rect"])
        if crop.convert("L").resize((1,1)).getpixel((0,0))<68:
            crop=crop.point([round(255*(k/255)**.55) for k in range(256)]*3)
        sheet.paste(crop.resize((140,94),Image.LANCZOS),(x,y+16))
        draw.text((x+1,y),str(i)+" "+r["country"]+" "+r.get("prior",r["kind"]),fill="white")
        if i%80==79 or i==len(rows)-1:
            sheet.save(out/("%04d.jpg"%(i//80*80)),quality=94)
    (out/"rows.json").write_bytes(encode(rows))
    print(len(rows),Counter(r["kind"] for r in rows),Counter(r["vehicle"] for r in rows),digest(out/"rows.json"))


if __name__=="__main__":
    local()
    boards(new_dir(HOME/sys.argv[1]))
