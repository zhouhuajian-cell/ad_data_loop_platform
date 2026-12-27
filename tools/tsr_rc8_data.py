"""Add only inspected negative frames/crops. Materialized files use private local copies."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json
import io
from PIL import Image
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import CLASSES,PINS,checked
from tsr_rc4_full import encode
from tsr_rc8_gt import VERSION, intersects, sha
from tsr_rc8_stage import GT, TRUTH, raw_pair, save
from tsr_rc8_review import road, REAL, load_image
from tsr_rc8_sampler import schedule
from tsr_rc8_forward import PANELS, samples

BOARDS = ("chips34", "chips1", "chips2", "old1", "patches34", "patches1", "patches2")
SCRIPT = Path(__file__).resolve()


def decisions(base, selection):
    if set(selection)!=set(BOARDS):
        raise ValueError("missing training boards")
    for folder in BOARDS:
        src=base/folder
        r=selection[folder]
        info=json.loads((src/"frozen.json").read_bytes())
        if (r["reviewer"]!="assistant_visual" or r["role"]!="train" or not info["training_only"]
                or info["version"]!=VERSION or r["records"]!=info["records"]):
            raise ValueError("review provenance")
        rows=json.loads(checked(src,"mapping.json",r["records"]))
        data=r["decisions"]
        if info["mode"]=="chip":
            if not isinstance(data,dict) or any(k not in ("front","ad","rear","junk") for k in data.values()):
                raise ValueError("unsupported region decision")
        elif info["mode"]=="context" and isinstance(data,list) and len(data)==len(set(data)):
            data={str(i):"negative" for i in data}
        else:
            raise ValueError("missing review scope")
        for key,label in data.items():
            idx=int(key)
            if not 0<=idx<len(rows):
                raise ValueError("unknown decision")
            item=rows[idx]
            if (item["index"]!=idx or item["split"]!="train" or item["country"]=="RO"
                    or ("box" in item)!=(label!="negative")):
                raise ValueError("test or non-matching decision")
            yield dict(item,board=folder,decision=label,reviewer=r["reviewer"])


def blockers(v, w, base):
    control=json.loads(checked(base,"truth2/lock.json",TRUTH))
    skip=set(control["blocked_train"])
    skip.update(key for _,key,_ in samples(base,["native","external","calibration","site"]))
    skip.update(r["sha"] for r in road(base,"test"))
    for key,r in json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"].items():
        if r["split"]!="train":
            skip.add(key)
    for r in json.loads(checked(w,"real-training.json",REAL)):
        if r["split"]!="train":
            skip.add(r["sha"])
    for cc in ("BR","TH"):
        for r in map(json.loads,(w/cc/"index.jsonl").read_bytes().splitlines()):
            if "error" not in r and r["split"]!="train":
                skip.add(r["sha"])
    return skip


def enroll(base,v,w,dest,selection,prior_keys):
    recent={r["sha"]:r for r in road(base,"train")}
    old=json.loads(checked(w,"real-training.json",REAL))
    older={r["sha"]:r for r in old if r["split"]=="train" and r["origin"] in ("BR","TH")}
    front=defaultdict(list)
    for r in old:
        if r["label"]=="front":
            front[r["sha"]].append(r["box"])
    prohibited=blockers(v,w,base)
    kept=[]
    counts=Counter()
    for r in decisions(base,selection):
        k=r["sha"]
        if r["board"]=="old1":
            item=older[k]
            path=w/item["file"]
        else:
            item=recent[k]
            path=Path(item["path"])
        if str(path)!=r["path"] or item["source"]!=r["source"] or item["country"]!=r["country"]:
            raise ValueError("source or country changed")
        if k in prohibited:
            counts["protected"]+=1
            continue
        if r["decision"]=="front":
            front[k].append(r["box"])
        kept.append(r)

    seen=set(prior_keys)
    with (dest/"negative.jsonl").open("xb") as neg, (dest/"review.jsonl").open("xb") as tag:
        for r in kept:
            k=r["sha"]
            if r["decision"]!="negative":
                if r["decision"]!="front" and any(intersects(r["box"],p) for p in front[k]):
                    counts["conflict_region"]+=1
                    continue
                counts["crop_"+r["decision"]]+=1
                tag.write(encode(r))
                continue
            if any(intersects(r["rect"],p) for p in front[k]):
                counts["conflict_context"]+=1
                continue
            im=load_image(r,(base,w))
            l,t,u,b=r["rect"]
            if (not 0<=l<u<=im.width or not 0<=t<b<=im.height or min(u-l,b-t)<160
                    or r["full"]!=([l,t,u,b]==[0,0,*im.size])):
                raise ValueError("invalid context")
            if r["full"]:
                image=checked(base, r["path"], k)
            else:
                buf=io.BytesIO()
                im.crop((l,t,u,b)).save(buf,format="JPEG",quality=97,subsampling=0)
                image=buf.getvalue()
            key=sha(image)
            if key in seen or key in prohibited:
                counts["duplicate"]+=1
                continue
            seen.add(key)
            row=dict(r,name="negative_"+key,kind="negative",negative_type=r["kind"],
                     image_sha=key,label_sha=sha(b""),boxes=0)
            save(dest,row,image,b"")
            neg.write(encode(row))
            counts["full" if r["full"] else "context"]+=1
            counts["kind_"+r["kind"]]+=1
    return counts


def records(dest, lock):
    for filename,key in (("positives","positive"),("negative","negative")):
        yield from map(json.loads,checked(dest,filename+".jsonl",lock[key]).splitlines())


def verify(dest, pin, content=False):
    stamp=json.loads(checked(dest,"ready.json",pin))
    if (stamp["gt"]!=GT or stamp["truth"]!=TRUTH or stamp["panels"]!=PANELS
            or not stamp["validation_only"] or stamp["approved"] or stamp["version"]!=VERSION):
        raise ValueError("dataset version or authorization drift")
    checked(dest,"review.jsonl",stamp["reviews"])
    checked(dest,"data.yaml",stamp["yaml"])
    plan=json.loads(checked(dest,"plan.json",stamp["plan"]))
    rows=list(records(dest,stamp))
    for split in ("train","val"):
        names=[r["name"] for r in rows if r["split"]==split]
        for folder,ext in (("images",".jpg"),("labels",".txt")):
            items=dest/folder/split
            if (local_root(items)!=items or {p.name for p in items.iterdir()}!={n+ext for n in names}
                    or len(names)!=len(set(names))):
                raise ValueError("missing or unexpected training input")
    if content:
        for row in rows:
            raw_pair(dest,row)
    expected,info=schedule([r for r in rows if r["split"]=="train"])
    if expected!=plan or info!=stamp["schedule"]:
        raise ValueError("schedule changed")
    return rows,plan,stamp


def seal(base,v,w,dest,positive,review):
    start=json.loads(checked(dest,"positive-lock.json",positive))
    if start["gt"]!=GT or start["truth"]!=TRUTH or start["counts"]["train"]!=70257:
        raise ValueError("wrong base dataset")
    prior=list(map(json.loads,checked(dest,"positives.jsonl",start["positive"]).splitlines()))
    source=json.loads(checked(base,"visual-training.json",review))
    counts=enroll(base,v,w,dest,source,{r["image_sha"] for r in prior})
    if counts["full"]<1 or counts["context"]<1:
        raise ValueError("negative coverage")
    train=[r for r in prior if r["split"]=="train"]
    train.extend(map(json.loads,(dest/"negative.jsonl").read_bytes().splitlines()))
    order,stats=schedule(train)
    (dest/"plan.json").write_bytes(encode(order))
    spec=dict(path=str(dest),train="images/train",val="images/val",names=list(CLASSES))
    (dest/"data.yaml").write_bytes(encode(spec))
    info=dict(version=VERSION,gt=GT,truth=TRUTH,panels=PANELS,positive=start["positive"],
              visual=review,counts=counts,negative=digest(dest/"negative.jsonl"),reviews=digest(dest/"review.jsonl"),
              schedule=stats,plan=digest(dest/"plan.json"),yaml=digest(dest/"data.yaml"),
              script=digest(SCRIPT),validation_only=True,approved=[])
    with (dest/"ready.json").open("xb") as file:
        file.write(encode(info))
    pin=digest(dest/"ready.json")
    verify(dest,pin)
    print(info)
    print("dataset",pin)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v","w","dest"):
        p.add_argument(k,type=Path)
    p.add_argument("positive")
    p.add_argument("review")
    a=p.parse_args()
    seal(local_root(Path.cwd()),local_root(a.v),local_root(a.w),local_root(a.dest),a.positive,a.review)
