"""Build a private RC8 copy. No links, no YOLO sidecars next to GT or the current fit."""
import argparse
from collections import Counter
from pathlib import Path
import json
import shutil
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS, checked, CLASSES
from tsr_rc4_full import encode, parse
from tsr_rc5_detector import DATA, check_manifest
from tsr_rc8_gt import VERSION, new_dir, intersects, MARGIN, pad, tile_labels
from tsr_rc8_review import road

GT = "d67624e6d65327e104ba4d415edc1f78658eb48374309ab3e476f5746946b33f"
TRUTH = "79ea7a084a01f24a70a8b5fcc6d2f34b059327061b032bfd6c56763fdcb61dca"


def save(root, r, image, labels):
    for folder, suffix, raw in (("images", ".jpg", image), ("labels", ".txt", labels)):
        f = root/folder/r["split"]/(r["name"]+suffix)
        with f.open("xb") as dst:
            dst.write(raw)


def raw_pair(root, r):
    split, name = r["split"], r["name"]
    return (checked(root, Path("images")/split/(name+".jpg"), r["image_sha"]),
            checked(root, Path("labels")/split/(name+".txt"), r["label_sha"]))


def stage(v, old, base, out):
    if shutil.disk_usage(out).free < 200*(1<<30):
        raise RuntimeError("insufficient local SSD reserve")
    for split in ("train", "val"):
        for folder in ("images", "labels"):
            (out/folder/split).mkdir(parents=True)
    gt = local_root(base/"gt02")
    meta = json.loads(checked(gt, "complete.json", GT))
    holdout = json.loads(checked(base, "truth2/lock.json", TRUTH))
    catalog = json.loads(checked(v, "sources.json", PINS["sources.json"]))["selected"]
    reserved = {r["sha"] for rows in json.loads(checked(v,"holdout-all/test.json",
                PINS["holdout-all/test.json"])).values() for r in rows}
    reserved.update(r["sha"] for r in road(base,"test"))
    reserved.update(holdout["blocked_train"])
    audit = {r["sha"]:r for r in map(json.loads, checked(gt,"ledger.jsonl",meta["ledger"]).splitlines())}
    current = check_manifest(old)
    if meta["base"]!=DATA or len(audit)!=58640:
        raise ValueError("dataset provenance")
    counters=Counter()
    names=set()
    hashes=set()
    ids={"train":set(),"val":set()}
    def deliver(row, raw, txt):
        s, name, key = row["split"], row["name"], row["sha"]
        if (s not in ids or row["country"]!=audit[key]["country"] or row["country"]=="RO"
                or not row["boxes"] or row["boxes"]!=len(txt.splitlines())
                or name in names or row["image_sha"] in hashes or key in reserved
                or row["image_sha"] in reserved or Path(name).name!=name):
            raise ValueError("source overlap, missing boxes or invalid name")
        ids[s].add(key)
        hashes.add(row["image_sha"])
        names.add(name)
        save(out,row,raw,txt)
        log.write(encode(row))
        counters[s]+=1
        counters[s+"_boxes"]+=row["boxes"]
        if len(names)%5000==0:
            print(len(names),counters,flush=True)
            if shutil.disk_usage(out).free<100*(1<<30):
                raise RuntimeError("disk reserve")
    with (out/"positives.jsonl").open("xb") as log:
        prior = checked(old, "manifest.jsonl", current["manifest_sha"])
        for r in map(json.loads, prior.splitlines()):
            expected=catalog[r["sha"]]
            if any(expected[k]!=r[k] for k in ("country","split","path")):
                raise ValueError("prior split changed")
            deliver(r,*raw_pair(old,r))
        for r in map(json.loads, checked(gt,"positive.jsonl",meta["manifest"]).splitlines()):
            key=r["sha"]
            record=audit[key]
            if (r["split"]!="train" or record["status"]!="train"
                    or r["path"]!=record["path"] or r["xml_sha"]!=record["xml_sha"]):
                raise ValueError("unsafe supplement")
            xml=checked(v/"raw",Path(r["path"]).with_suffix(".xml"),r["xml_sha"])
            boxes,excluded=parse(xml,record["size"])
            image,labels=raw_pair(gt,r)
            if (any(intersects(r["rect"],pad(obj,MARGIN)) for obj in excluded)
                    or labels.decode().splitlines()!=tile_labels(boxes,r["rect"])):
                raise ValueError("excluded zone in detector data")
            deliver(r,image,labels)
    if (ids["train"] & ids["val"] or len(ids["train"])!=49313 or len(ids["val"])!=8260
            or counters["train"]!=70257 or counters["val"]!=8260):
        raise ValueError("incomplete detector data")
    result = dict(version=VERSION, gt=GT, truth=TRUTH, previous=DATA,
                  positive=digest(out/"positives.jsonl"),counts=counters,
                  unique={s:len(v) for s,v in ids.items()}, taxonomy=list(CLASSES),
                  script=digest(Path(__file__)), validation_only=True,approved=[])
    (out/"positive-lock.json").write_bytes(encode(result))
    print(result)
    print("pin",digest(out/"positive-lock.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v","previous","out"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    stage(local_root(a.v),local_root(a.previous),local_root(Path.cwd()),new_dir(a.out))
