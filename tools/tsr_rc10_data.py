"""RC10 train-only dataset, disjoint held-out frames, deterministic event-balanced sampler."""
import sys
import random
import hashlib
from tsr_rc10_scope import (HOME,DATA,B,V,VERSION,checked,held,encode,new_dir,local,require,
                            digest,verify,Counter,defaultdict,json,Path,math)
from tsr_rc10_regions import clean,build,area
from tsr_rc8_stage import raw_pair,save
from tsr_rc8_sampler import allocations
from tsr_rc8_review import road,mined
from tsr_rc4_tiles import CLASSES
from tsr_rc8_gt import intersects
from tsr_mining import iou
import io
from PIL import Image

GROUP="b758ac5b607cafb838d9f0eccc4f712b456632821191bbec2ad10b917dc83520"
SCOPE="867209f06fb8b6603a5fb11c3df47eadd88dadbc1221b92a1550d9a2f749a180"
SELECTION="0f575a0b93cfcaa12f879fbaacc6327a72f6f4222404eb82b4f13deb78694826"
BOARD="1fc70840a5ea5f19d4688a1e6d658b9c44d067a8d1dc67378185a52283ecd35f"
SEED=20261228


def ledger():
    meta=json.loads(checked(HOME/"group1","ready.json",GROUP))
    return {r["sha"]:r for r in map(json.loads,checked(HOME/"group1","events.jsonl",meta["events"]).splitlines())}


def selection():
    review=json.loads(checked(HOME/"src","selected.json",SELECTION))
    rows=json.loads(checked(HOME/"crops1","rows.json",BOARD))
    require(rows==sorted(build(),key=lambda r:(r["kind"],r["sha"])) and review["manifest"]==BOARD
            and review["stage"]=="train" and review["source"]=="assistant_visual","board mismatch")
    for key,label in review["decisions"].items():
        r=rows[int(key)]
        require((label in ("ad","rear","junk") if r["kind"]=="candidate" else label=="negative")
                and r["country"]!="RO" and r["split"]=="train","invalid decision")
        yield dict(r,decision=label,review_id=int(key))


def enrich(dest,seen,protected):
    extra=defaultdict(list)
    for r in selection():
        extra[r["sha"]].append(r)
    info=json.loads(checked(B/"dataset01","ready.json",DATA))
    marks=defaultdict(list)
    for row in map(json.loads,checked(B/"dataset01","review.jsonl",info["reviews"]).splitlines()):
        marks[row["sha"]].append(row)
    counts=Counter()
    for src in mined(B,["mine1","mine2","mine3","mine4"]):
        k=src["sha"]
        if k in protected:
            continue
        image=Image.open(io.BytesIO(checked(B,Path(src["path"]),k))).convert("RGB")
        positive=[r["box"] for r in marks[k] if r["decision"]=="front"]
        boxes=[r["box"] for r in src["proposals"]]
        offered=[]
        for r in extra[k]:
            if not clean(r["rect"],positive):
                continue
            if r["kind"]=="candidate" and any(iou(r["box"],box)<.45 and intersects(r["rect"],box) for box in boxes):
                continue
            offered.append((r["rect"],None,r.get("prior",r["decision"] if r["kind"]=="candidate" else "road"),r["review_id"]))
        # Tight weak crops only. Never label a partially inspected full frame as complete.
        for box in sorted(positive,key=area,reverse=True)[:3]:
            x,y,u,b=box
            if min(u-x,b-y)<12 or max(u-x,b-y)>420 or min(x,y,1920-u,1080-b)<3:
                continue
            s=max(220,round(max(u-x,b-y)*3.5))
            l=max(0,min(1920-s,(x+u-s)//2))
            t=max(0,min(1080-s,(y+b-s)//2))
            rect=[l,t,min(1920,l+s),min(1080,t+s)]
            if any(intersects(rect,z) and iou(box,z)<.9 for z in boxes+positive):
                continue
            offered.append((rect,box,"weak_front",None))
        for rect,box,kind,index in offered:
            l,t,r,b=rect
            if min(r-l,b-t)<48:
                continue
            buf=io.BytesIO()
            image.crop(rect).save(buf,format="JPEG",quality=95,subsampling=0)
            raw=buf.getvalue()
            key=hashlib.sha256(raw).hexdigest()
            if key in seen or key in protected:
                continue
            seen.add(key)
            label=b""
            if box:
                x0,y0,x1,y1=box
                require(l<=x0<x1<=r and t<=y0<y1<=b,"truncated panel")
                label=("0 %.9f %.9f %.9f %.9f\n"%(((x0+x1)/2-l)/(r-l),((y0+y1)/2-t)/(b-t),
                        (x1-x0)/(r-l),(y1-y0)/(b-t))).encode()
            row=dict(sha=k,image_sha=key,label_sha=hashlib.sha256(label).hexdigest(),
                     name=("weak_" if box else "negative_")+key,kind="weak" if box else "negative",
                     reviewer="assistant_visual",source=src["source"],vehicle=Path(src["source"]).parts[3],
                     review_id=index,rect=rect,detail=kind,weak=True,country=src["country"],
                     boxes=int(bool(box)),split="train",route=src["source"],event=k)
            save(dest,row,raw,label)
            yield row


def make_plan(rows,steps=32768):
    rng=random.Random(SEED)
    order=[[],[],[]]
    groups=defaultdict(list)
    route=Counter()
    event=Counter()
    kinds=Counter()
    for r in rows:
        require(r["split"]=="train" and r["country"]!="RO","train only")
        if r["kind"]=="negative":
            require(not r["boxes"] and r["reviewer"]=="assistant_visual","bad negative")
            bucket="neg"
        elif r["kind"]=="weak":
            require(r["boxes"]==1 and r["reviewer"]=="assistant_visual","bad weak box")
            bucket="weak"
        else:
            require(r["boxes"]>0,"missing foreground")
            bucket=r["country"]
        groups[bucket].append(r)
        route[r["route"]]+=1
        event[r["event"]]+=1
    total=3*steps
    extra={key:min(4*len(groups[key]),round(total*share)) for key,share in (("neg",.065),("weak",.035))}
    counts={k:len(g) for k,g in groups.items() if k not in extra}
    target=dict(allocations(counts,total-sum(extra.values())),**extra)
    index=0
    for key in sorted(target):
        pool=sorted(groups[key],key=lambda r:r["name"])
        budget=target[key]
        require(len(pool)<=budget<=4*len(pool),"invalid exposure cap")
        def rank(r):
            weight=(1.6 if r["kind"] in ("flat","tiny","mixed","dim","small") else 1)
            return -math.log(max(1.e-12,rng.random()))*route[r["route"]]**.25*event[r["event"]]**.65/weight
        while budget:
            part=sorted(pool,key=rank)[:budget]
            rng.shuffle(part)
            for r in part:
                order[index%3].append(r["name"])
                index+=1
                kinds[r["kind"]]+=1
            budget-=len(part)
    for ls in order:
        rng.shuffle(ls)
    hits=Counter(n for ls in order for n in ls)
    require(len(hits)==len(rows) and max(hits.values())<=4 and all(len(ls)==steps for ls in order),"bad schedule")
    return order,dict(kinds=kinds,quotas=target)


def prepare(dest):
    rows,_,_=verify(B/"dataset01",DATA)
    groups=ledger()
    protected=held()
    for split in ("train","val"):
        for kind in ("images","labels"):
            (dest/kind/split).mkdir(parents=True)
    kept=[]
    seen=set()
    by_event=defaultdict(list)
    for r in rows:
        if r["split"]=="val":
            kept.append(r)
        elif r["kind"]=="negative":
            require(r["sha"] not in protected,"held-out negative")
            kept.append(dict(r,event=r["sha"],route=r["source"],weak=True))
        else:
            g=groups[r["sha"]]
            if g["leader"]!=g["sha"] and r["kind"]=="full":
                continue
            by_event[g["event"]].append(dict(r,event=g["event"],route=g["route"],time=g["time"]))
    # Retain all detail crops. Cap dense streams of full views at four spaced moments per event.
    for ls in by_event.values():
        full=sorted([r for r in ls if r["kind"]=="full"],key=lambda r:r["time"])
        kept.extend([r for r in ls if r["kind"]!="full"])
        kept.extend(full if len(full)<=4 else [full[round((len(full)-1)*j/3)] for j in range(4)])
    for i,r in enumerate(kept):
        if i%5000==0:
            print("copy",i,len(kept),flush=True)
        seen.add(r["image_sha"])
        save(dest,r,*raw_pair(B/"dataset01",r))
    added=list(enrich(dest,seen,protected))
    kept.extend(added)
    train=[r for r in kept if r["split"]=="train"]
    require(not {r["sha"] for r in train}&protected and len(kept)-len(train)==8260,"leak or missing val")
    order,stats=make_plan(train)
    spec=dict(path=str(dest),train="images/train",val="images/val",names=list(CLASSES))
    (dest/"data.yaml").write_bytes(encode(spec))
    (dest/"plan.json").write_bytes(encode(order))
    with (dest/"rows.jsonl").open("xb") as f:
        for r in kept:
            f.write(encode(r))
    report=dict(version=VERSION,base=DATA,group=GROUP,scope=SCOPE,selection=SELECTION,
                script=digest(Path(__file__)),approved=[],validation_only=True,
                plan=digest(dest/"plan.json"),yaml=digest(dest/"data.yaml"),rows=digest(dest/"rows.jsonl"),
                train=len(train),sources=len({r["sha"] for r in train if not r.get("weak")}),
                kinds=Counter(r["kind"] for r in train),added=Counter(r["detail"] for r in added),
                vehicles=Counter(r["vehicle"] for r in added),schedule=stats)
    require(len(report["vehicles"])==5 and report["added"]["weak_front"]>0,"missing vehicle views")
    (dest/"ready.json").write_bytes(encode(report))
    print(report,flush=True)


def verify10(dest,pin,content=False):
    m=json.loads(checked(dest,"ready.json",pin))
    require(m["base"]==DATA and m["group"]==GROUP and m["scope"]==SCOPE and not m["approved"]
            and m["script"]==digest(Path(__file__)) and m["validation_only"],"data signature")
    checked(dest,"data.yaml",m["yaml"])
    rows=list(map(json.loads,checked(dest,"rows.jsonl",m["rows"]).splitlines()))
    train=[r for r in rows if r["split"]=="train"]
    require(not {r["sha"] for r in train}&held(),"overlap")
    if content:
        for r in rows:
            raw_pair(dest,r)
    plan=json.loads(checked(dest,"plan.json",m["plan"]))
    require(make_plan(train)==(plan,m["schedule"]),"plan changed")
    return rows,plan,m


if __name__=="__main__":
    local()
    prepare(new_dir(HOME/sys.argv[1]))
