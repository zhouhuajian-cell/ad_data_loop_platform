"""Offline, local-only end-to-end trial on indexed real camera frames. Never publishes a job."""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import xml.etree.ElementTree as ET

import cv2
import torch
from PIL import Image

import perception_engine
from tsr_country import Release,digest
from tsr_mining import iou
from tsr_production import usable,simulate,update_xml,verify_render
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_delivery_quality import screen


def routes(source,country):
    frames={r["sha"]:r for r in map(json.loads,open(source/"index.jsonl")) if "error" not in r}
    pool=[]
    for proposal in map(json.loads,open(source/"proposals.jsonl")):
        x,y,r,b=proposal["box"]
        short=min(r-x,b-y)
        if (proposal["split"]!="holdout" or short<39 or proposal["det"]<.55
                or max(r-x,b-y)>1.33*short or proposal["category"] not in (0,1)):
            continue
        entry=frames[proposal["sha"]]
        if entry["split"]!="holdout" or country!=proposal["origin"]:
            raise ValueError("mixed countries or sources")
        pool.append((short*proposal["det"],entry,proposal))
    return sorted(pool,key=lambda r:-r[0])


def simulation_xml(image):
    h,w=image.shape[:2]
    doc=ET.Element("Image",width=str(w),height=str(h),annotationScope="simulation-target-only",
                   provenance="machine-simulation",reviewOnly="true")
    node=ET.SubElement(ET.SubElement(doc,"LabelInfo"),"TrafficSign",Amount="1")
    ET.SubElement(node,"Object",ID="1",labelType="POS")
    return doc


def trial(miner,release,root,country,out,limit):
    # Frames without source XML are partial, synthetic target annotations only.
    dest=out/country
    dest.mkdir(exist_ok=True)
    counters=Counter()
    completed=set()
    used=set()
    targets=set(release.data["routes"][country]["assets"]) & set(release.data["routes"][country]["labels"])
    targets.discard("Other")
    def detect(bgr):
        if free()<2400:
            raise RuntimeError("GPU headroom low")
        return miner.match([Image.fromarray(bgr[:,:,::-1])],country,verification=True)[0]
    for _,frame,proposal in routes(root/country,country):
        if len(used)>=limit or completed==targets:
            break
        sha=frame["sha"]
        if sha in used:
            continue
        used.add(sha)
        img_file=root/country/"holdout"/(frame["packet"]+".jpg")
        if digest(img_file)!=sha:
            raise ValueError("source changed")
        im=cv2.imread(str(img_file))
        hits=detect(im)
        index=max(range(len(hits)),key=lambda i:iou(hits[i]["box"],proposal["box"]),default=None)
        if index is None:
            counters["empty"]+=1
            continue
        hit=hits[index]
        if not usable(hit) or iou(hit["box"],proposal["box"])<.6 or hit["fine_code"] not in (
                "max_speed","Ban_NoEntry","Ban_NoPass","Ban_Overtaking","Ban_Turn","Ban_TurnLeft","Ban_TurnRight"):
            counters["weak_or_incompatible_source"]+=1
            continue
        for target in sorted(targets-completed):
            if hit["fine_code"]==target:
                continue
            try:
                result,record=simulate(release,im,hits,index,target,"circle")
                jpeg,record=verify_render(result,record,detect)
                record=screen(im,jpeg,record)
                xml=update_xml(simulation_xml(im),0,record)
            except ValueError as exc:
                counters[str(exc)]+=1
                continue
            record.update(jpeg_sha256=hashlib.sha256(jpeg).hexdigest(),xml_sha256=hashlib.sha256(xml).hexdigest())
            key=sha+"-"+target
            (dest/(key+".jpg")).write_bytes(jpeg)
            (dest/(key+".xml")).write_bytes(xml)
            snapshot=dict(source=frame["path"],source_sha=sha,source_frame=frame["number"],record=record,
                          camera=frame["camera"],source_ns=frame["ns"],packet=frame["packet"])
            (dest/(key+".json")).write_text(json.dumps(snapshot,ensure_ascii=False))
            completed.add(target)
            print(country,target,record["verification"]["fine_score"],record["geometry_iou"],flush=True)
            break
    summary=dict(country=country,candidate=release.pin,frames=len(used),attempt_failures=counters,
                 covered=sorted(completed),unfilled=sorted(set(release.classes)-{"Other"}-completed),review_only=True)
    (out/(country+".json")).write_text(json.dumps(summary,indent=2,ensure_ascii=False))
    print(country,summary,flush=True)


def run(root,out,limit):
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required for isolated run")
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(.42)
    cv2.setNumThreads(1)
    manifest=Path((root/"candidate.txt").read_text())
    release=Release(manifest,manifest.parent.name,evaluation=True)
    miner=perception_engine.traffic_sign_miner(dict(expand=False,confidence=.35))
    miner.release=release
    out.mkdir(exist_ok=False)
    for country in ("BR","TH"):
        trial(miner,release,root,country,out,limit)
    package(out,release)


def package(out,release):
    from tsr_delivery_pack import build
    for country in ("BR","TH"):
        entries=[]
        for file in sorted((out/country).glob("*.json")):
            record=json.loads(file.read_bytes())
            entries.append(dict(record,jpg=file.with_suffix(".jpg").read_bytes(),
                                xml=file.with_suffix(".xml").read_bytes()))
        if entries:
            result=build(out/"review-only",entries,release,country)
            if not result["review_only"]:
                raise ValueError("candidate must not be issued")
            (out/(country+"-pack.json")).write_text(json.dumps(result,indent=2,ensure_ascii=False))
            print("pack",country,result["count"],flush=True)



if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--limit",type=int,default=24)
    parser.add_argument("--trial",default="trial-1")
    args=parser.parse_args()
    if Path(args.trial).name!=args.trial or not args.trial.startswith("trial-") or not 1<=args.limit<=200:
        raise ValueError("invalid trial")
    from tsr_rc3_local import local_root
    root=local_root(Path.cwd())
    with training_lease():
        run(root,root/args.trial,args.limit)
