"""Materialize auditable training inputs, preserving original image files."""
from collections import Counter
from pathlib import Path
import json
import os
import random
import hashlib
from PIL import Image
from tsr_overseas_dataset import full_split
from train_tsr_sign_global_multi import map_coarse
from tsr_mining import CLASSES
from tsr_country import digest
from tsr_v3_freeze import COUNTRIES


def hard_view(jpg, lines, patch, rng):
    """Use only a reviewed crop and keep every annotated sign unobstructed."""
    with Image.open(jpg) as src:
        im = src.convert("RGB")
    w,h = im.size
    protected=[]
    for line in lines:
        _,x,y,a,b = map(float,line.split())
        protected.append(((x-a/2)*w-6,(y-b/2)*h-6,(x+a/2)*w+6,(y+b/2)*h+6))
    target = rng.uniform(.022,.086)*w
    pw,ph = [max(1,int(d*target/max(patch.size))) for d in patch.size]
    for _ in range(64):
        x,y = rng.randrange(0,w-pw),rng.randrange(0,int(.63*h)-ph)
        if all(x+pw<l or y+ph<t or x>r or y>b for l,t,r,b in protected):
            im.paste(patch.resize((pw,ph),Image.BILINEAR),(x,y))
            return im
    raise RuntimeError("no safe placement")


def build(root):
    test=root/"holdout-all/test.json"
    if digest(test)!="6ef6139a9cba668cfdd8ab963a23110f2a2a58ca1435c7116c3e9c9c8a558fe5":
        raise ValueError("holdout changed")
    held={r["sha"] for rows in json.loads(test.read_bytes()).values() for r in rows}
    raw=root/"raw"
    copies={}
    for line in (root/"copies.jsonl").read_text().splitlines():
        rel,xsha,sha=json.loads(line)
        xml=raw/rel
        jpg=xml.with_suffix(".jpg")
        if digest(xml)!=xsha or digest(jpg)!=sha:
            raise ValueError(rel)
        copies[jpg]=sha
    if len(copies)!=58640:
        raise ValueError("paired input count")
    print("source hashes verified",len(copies),flush=True)
    train,val=full_split(raw,root,map_coarse)
    labels={}
    conflict=set()
    for _,(src,lines) in val+train:
        sha=copies[src]
        if labels.setdefault(sha,sorted(lines))!=sorted(lines):
            conflict.add(sha)
    skipped=Counter()
    chosen={}
    dataset=root/"dataset"
    rng=random.Random(20261226)
    for split,items in [("val",val),("train",train)]:
        counts=Counter()
        images=dataset/"images"/split
        targets=dataset/"labels"/split
        for folder in (images,targets):
            folder.mkdir(exist_ok=True,parents=True)
        pool=[]
        for cc,(src,lines) in items:
            sha=copies[src]
            if sha in held or sha in conflict or sha in chosen:
                skipped["external" if sha in held else "conflict" if sha in conflict else "duplicate"]+=1
                continue
            chosen[sha]=dict(country=cc,path=str(src.relative_to(raw)),split=split)
            counts[cc]+=1
            dst=images/(sha+".jpg")
            if not dst.exists():
                os.link(src,dst)
            elif not os.path.samefile(src,dst):
                raise ValueError("stale image")
            (targets/(sha+".txt")).write_text("\n".join(lines)+"\n")
            pool.append((src,lines))
        print(split,counts,flush=True)
        if split=="train" and set(counts)!=set(COUNTRIES)-{"RO"}:
            raise ValueError("missing training country")
    weak=json.loads((root/"weak.json").read_bytes())
    rng.shuffle(pool)
    augment=[]
    for i,row in enumerate(weak):
        path=Path(row["source"])
        if digest(path)!=row["sha"] or row["sha"] in held or row["sha"] in chosen:
            raise ValueError("hard-negative source overlap or drift")
        x,y,r,b=row["proposal"][:4]
        with Image.open(path) as img:
            crop=img.crop((int(x),int(y),int(r),int(b))).convert("RGB")
        for j in range(10):
            src,lines=pool.pop()
            name=f"hard_{i}_{j}"
            hard_view(src,lines,crop,rng).save(images/(name+".jpg"),quality=95)
            (targets/(name+".txt")).write_text("\n".join(lines)+"\n")
            augment.append([name,copies[src],row["sha"],row["kind"]])
    split_counts=Counter(row["split"] for row in chosen.values())
    if sum(split_counts.values())+sum(skipped.values())!=len(train)+len(val):
        raise ValueError("accounting")
    spec=dict(path=str(dataset),train="images/train",val="images/val",names=list(CLASSES))
    (root/"dataset.yaml").write_text(json.dumps(spec))
    (root/"sources.json").write_text(json.dumps(dict(selected=chosen,augmented=augment)))
    summary=dict(counts=split_counts,skipped=skipped,augmented=len(augment),
                 sources=digest(root/"sources.json"),test=digest(test),raw=digest(root/"copies.jsonl"),
                 hard_inputs=digest(root/"weak.json"))
    (root/"prepared.json").write_text(json.dumps(summary))
    print(summary,flush=True)


if __name__=="__main__":
    build(Path.cwd())
