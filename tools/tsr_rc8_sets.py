"""Disjoint primary native diagnostics, human annotations, MTSD and calibration panels."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
from tsr_country import digest
from tsr_native_sample import nearest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import COUNTRIES,PINS,checked,sha
from tsr_rc4_full import parse,encode
from tsr_rc8_gt import VERSION,new_dir
from tsr_rc8_stage import GT,TRUTH
from tsr_rc8_review import road,REAL


def human_split(rows, train_times):
    """Set aside whole annotation directories, with a second 120 s buffer around dev."""
    groups = defaultdict(list)
    for r in rows:
        if nearest(train_times, r["stamp"]) >= 120:
            groups[r["group"]].append(r)
    total = sum(len(g) for g in groups.values())
    dev = []
    panel = []
    for name in sorted(groups, key=lambda s:sha(("rc8cal"+s).encode())):
        g = groups[name]
        if len(dev)+len(g) <= min(160, total//5):
            dev.extend(g)
        else:
            panel.extend(g)
    clocks = sorted(r["stamp"] for r in dev)
    return dev,[r for r in panel if nearest(clocks,r["stamp"])>=120]


def training_keys(v, w, base):
    index = json.loads(checked(base,"gt02/complete.json",GT))
    ledger = list(map(json.loads,checked(base,"gt02/ledger.jsonl",index["ledger"]).splitlines()))
    old = w/"full-gt"
    from tsr_rc5_detector import check_manifest
    dimensions = {r["sha"]:r["size"] for r in map(json.loads,checked(old,"manifest.jsonl",
                  check_manifest(old)["manifest_sha"]).splitlines()) if r["split"]=="val"}
    clocks = defaultdict(list)
    used = set()
    val = defaultdict(list)
    groups = set()
    for row in ledger:
        path = Path(row["path"])
        country = row["country"]
        stamp = float(path.stem)
        if row["status"]=="val":
            if row["prior"]==["full"]:
                val[country].append(dict(sha=row["sha"],country=country,path=str(v/"raw"/path),
                    xml=row["xml_sha"],stamp=stamp,group=str(path.parent),size=dimensions[row["sha"]]))
            continue
        if row["status"]=="unknown_group":
            continue
        used.add(row["sha"])
        clocks[country].append(stamp)
        groups.add(str(path.parent))
    for r in road(base,"train"):
        used.update((r["sha"],r["source_sha"]))
        clocks[r["country"]].append(r["time"])
    old = json.loads(checked(w,"real-training.json",REAL))
    used.update(r["sha"] for r in old)
    for cc in ("BR","TH"):
        for r in map(json.loads,(w/cc/"index.jsonl").read_bytes().splitlines()):
            if "error" not in r and r["split"]!="holdout":
                used.update((r["sha"],r["packet"]))
                clocks[cc].append(r["ns"]/1.e9)
    if len([r for rows in val.values() for r in rows]) != 8260:
        raise ValueError("unexpected prior validation count")
    return val, used, groups, clocks


def distribute(v,w,base):
    val, used, groups, clocks = training_keys(v, w, base)
    dev, site = [], []
    for cc in COUNTRIES:
        a,b = human_split(val[cc], sorted(clocks[cc]))
        dev.extend(a)
        site.extend(b)
    for r in dev+site:
        path = Path(r["path"])
        if r["group"] in groups or r["sha"] in used:
            raise ValueError("validation overlaps training")
        xml = checked(v/"raw",path.with_suffix(".xml"),r["xml"])
        boxes, blocked = parse(xml, r["size"])
        if blocked:
            raise ValueError("uncertain reference")
        r["labels"] = dict(front=[list(b[1:]) for b in boxes], ad=[],rear=[],ignore=[])
    external = []
    for cc, records in json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"])).items():
        for r in records:
            external.append(dict(country=cc,sha=r["sha"],path=str(v/"holdout-all"/(r["sha"]+".jpg")),
                            labels=dict(front=[o["box"] for o in r["objects"]],ad=[],rear=[],ignore=[])))
    info = json.loads(checked(base, "truth2/lock.json",TRUTH))
    blind = json.loads(checked(base, "truth2/blind.json",info["blind"]))
    if len(blind)!=603 or len(external)!=1468 or set(info["counts"])!=set(COUNTRIES)|{"RO"}:
        raise ValueError("incomplete benchmark")
    native = [r for r in blind if r["usable"] and not r["repeat"]]
    if len(native)!=572:
        raise ValueError("native count")
    return dict(calibration=dev,site=site,external=external,native=native),used


def freeze(v,w,base,out):
    splits, seen=distribute(v,w,base)
    counts={}
    pins={}
    for split,rows in splits.items():
        paths=defaultdict(Counter)
        f=out/(split+".jsonl")
        with f.open("xb") as h:
            for r in rows:
                if r["sha"] in seen or (split in ("site","calibration") and r["country"]=="RO"):
                    raise ValueError("evaluation split overlap")
                seen.add(r["sha"])
                c=paths[r["country"]]
                c["frames"]+=1
                c["boxes"]+=len(r["labels"]["front"])
                c["empty"]+=int(not r["labels"]["front"])
                h.write(encode(r))
        counts[split]=dict(paths)
        pins[split]=digest(f)
    report=dict(version=VERSION,ground_truth=GT,native=TRUTH,external=PINS["holdout-all/test.json"],
                code=digest(Path(__file__)),panels=pins,counts=counts,approved=[],validation_only=True)
    (out/"panels.json").write_bytes(encode(report))
    print({k:dict(Counter({c:x["frames"] for c,x in v.items()})) for k,v in counts.items()})
    print(digest(out/"panels.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v", "w", "out"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    freeze(local_root(a.v),local_root(a.w),local_root(Path.cwd()),new_dir(a.out))
