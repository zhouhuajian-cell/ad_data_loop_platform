"""Paired external detection, labelled time series and synchronized real VIN benchmark."""
from pathlib import Path
from collections import defaultdict
from time import perf_counter
import argparse
import json
import csv
import io
import numpy as np

from tsr_cascade import RC6,RC7,POLICY
from tsr_rc3_local import local_root
from tsr_rc4_tiles import CLASSES,COUNTRIES,PINS,checked
from tsr_rc4_summary import compare, METRICS
from tsr_rc5_detector import VERSION,check_model,config,write,RESERVE
from tsr_rc5_eval import baseline,read
from tsr_rc7_trt import Plan,pytorch,student,SIDE
from tsr_training_guard import training_lease
from tsr_country import digest
from tsr_acceptance import score,pairs
from tsr_mining import candidates
from tsr_v4 import PARENT


def compact(rows):
    return {key:score(data) for key,data in rows.items()}


def compare_modes(result,old,rc4,rc5,prior,phase,folder):
    failures={}
    with (folder/"detector.csv").open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["country","branch",*[k+"."+v for k,v in METRICS],"TP","FP","FN","failed"])
        for cc in (*COUNTRIES,"RO","INT8"):
            refs={k:old["countries"][cc][k] for k in ("production","v1","v2","v3","v3_rc2","v4_rc1","v4_rc2","v4_rc21","auto_front")}
            refs["rc4"]=rc4["countries"][cc]["full1152"]
            refs["rc5"]=rc5["countries"][cc]["high"]
            for name,data in prior.items():
                refs[name]=data["countries"][cc]["cascade"]
            trials=result["countries"][cc]
            for k,x in trials.items():
                rates,reasons=compare(x,refs)
                if old["countries"][cc]["frames"]<=x["frame"]["tp"]+x["frame"]["fn"]:
                    reasons.append("missing_negative_frames")
                if k=="cascade":
                    failures[cc]=reasons
                writer.writerow([cc,k,*rates,*[x["iou50"][n] for n in ("tp","fp","fn")],",".join(reasons)])
    result["blockers"]=failures


def infer_raw(model,frame,device="cuda"):
    import torch
    from ultralytics.data.augment import LetterBox
    from ultralytics.utils import ops,nms
    rgb=LetterBox((SIDE,SIDE),auto=False)(image=frame)[:,:,::-1]
    batch=torch.from_numpy(np.ascontiguousarray(rgb.transpose(2,0,1))).unsqueeze(0).to(device).float()/255
    raw=model(batch)
    if raw.shape!=(1,4+len(CLASSES),18900) or not torch.isfinite(raw).all():
        raise ValueError("invalid student output")
    pred=nms.non_max_suppression(raw,conf_thres=POLICY["weak"],iou_thres=.7,nc=len(CLASSES))[0]
    pred[:,:4]=ops.scale_boxes((SIDE,SIDE),pred[:,:4],frame.shape)
    return pred.cpu().tolist()


def rate(times,counts):
    return dict(frames=len(times),fps=len(times)/sum(times),p50_ms=float(1000*np.median(times)),
                p95_ms=float(1000*np.percentile(times,95)),counts=dict(counts))


def benchmark(sequence,folder,small,teacher,make,guard):
    import torch
    from tsr_rc3_road import first
    from collections import Counter
    # Read only the original local packet copies. Disk and network are outside these times.
    packets=[(r,checked(folder,r["file"],r["sha"])) for r in sequence]
    results={}
    for mode in ("small","teacher","spatial","temporal"):
        def step(item,cascade):
            r,raw=item
            frame=first(raw)
            if mode=="small":
                return candidates(small(frame),.35)
            if mode=="teacher":
                return candidates(teacher(frame),.35)
            return cascade.detect(frame,source=r["source"],seconds=r["t"],temporal=mode=="temporal")
        warmup=make()
        for item in packets[:8]:
            step(item,warmup)
        times=[]
        counts=Counter()
        torch.cuda.synchronize()
        for repeat in range(3):
            cascade=make()
            for i,item in enumerate(packets):
                if i%32==0:
                    guard()
                start=perf_counter()
                step(item,cascade)
                torch.cuda.synchronize()
                times.append(perf_counter()-start)
            counts.update(cascade.counts)
        results[mode]=rate(times,counts)
    return results


def run(phase,v,rc4,rc5,root,folder):
    import torch
    import cv2
    from PIL import Image
    from ultralytics import YOLO
    from perception_engine import traffic_sign_cascade
    old,four=baseline(rc4)
    five=read(rc5/"external/report.json")
    parent=read(rc5/"status.json")
    if (parent["stage"]!="review_required" or parent["report"]!=digest(rc5/"external/report.json")
            or five["test"]!=PINS["holdout-all/test.json"] or five["version"]!=VERSION):
        raise ValueError("unverified P2 test")
    heavy=rc5/"train/fit/weights/best.pt"
    if digest(heavy)!=five["weight"] or digest(v/"tsr_sign_global_v3.pt")!=PARENT:
        raise ValueError("detector changed")
    size=five["size"]
    path=v/"tsr_sign_global_v3.pt" if phase=="rc6" else student(root/"student")
    previous={}
    for p in (["rc6"] if phase=="rc7" else ["rc6","rc7"] if phase=="trt" else []):
        data=read(root/p/"report.json")
        if data["test"]!=five["test"] or data["teacher"]!=five["weight"] or data["policy"]!=POLICY:
            raise ValueError("evaluation split or route drift")
        previous[p]=data
    sequences=root/"seq-1"
    stream=read(sequences/"index.json")
    held=json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    origins=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    ids=[r["sha"] for g in held.values() for r in g]
    if (set(held)!=set(COUNTRIES)|{"RO"} or len(ids)!=1468 or len(set(ids))!=len(ids)
            or set(ids).intersection(origins) or any(origins[r["sha"]]["split"]!="val" for r in stream["labelled"])):
        raise ValueError("holdout coverage or isolation failed")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    torch.cuda.set_per_process_memory_fraction(.52)
    small_net=Plan(root/"plan",path) if phase=="trt" else pytorch(path,"cuda")
    big_net=YOLO(str(heavy))
    check_model(big_net.model)
    if list(big_net.names.values())!=list(CLASSES):
        raise ValueError("P2 class order")
    spec=dict(phase=phase,version=RC6 if phase=="rc6" else RC7,
              student=digest(path),teacher=digest(heavy),size=size,policy=POLICY,
              sequence=digest(sequences/"index.json"),test=five["test"],backend="trt" if phase=="trt" else "torch",
              engine=digest(root/"plan/student.engine") if phase=="trt" else None)
    write(folder/"policy.json",spec)
    identity=digest(folder/"policy.json")
    results=dict(spec,validation_only=True,approved=[],countries={},temporal={},bundle=identity,
                 min_free_mib=torch.cuda.mem_get_info()[0]>>20)
    def guard():
        results["min_free_mib"]=min(results["min_free_mib"],torch.cuda.mem_get_info()[0]>>20)
        if results["min_free_mib"]<RESERVE:
            raise RuntimeError("insufficient free memory")
    def small(frame):
        return infer_raw(small_net,frame)
    def large(frame):
        det,=big_net.predict(frame,imgsz=size,device=0,batch=1,conf=.35,save=False,verbose=False)
        if not det.boxes.data.is_cuda:
            raise RuntimeError("GPU fallback")
        return det.boxes.data.cpu().tolist()
    def make():
        return traffic_sign_cascade(small,large,spec["version"],identity)
    def image(path,file,sha):
        with Image.open(io.BytesIO(checked(path,file,sha))) as im:
            return np.asarray(im.convert("RGB"))[:,:,::-1].copy()
    results["gpu"]=torch.cuda.get_device_name(0)
    results["throughput"]=benchmark(stream["video"],sequences,small,large,make,guard)
    pooled=defaultdict(list)
    cascade=make()
    with (folder/"predictions.jsonl").open("x") as log:
        for cc,items in held.items():
            stats=defaultdict(list)
            for item in items:
                guard()
                frame=image(v/"holdout-all",item["sha"]+".jpg",item["sha"])
                hits=cascade.detect(frame)
                pred=dict(cascade=hits,small=[h for h in hits if h["branch"]=="primary"])
                for name,values in pred.items():
                    stats[name].append((item["objects"],values))
                print(json.dumps(dict(sha=item["sha"],country=cc,hits=hits),allow_nan=False),file=log)
            results["countries"][cc]=compact(stats)
            if cc!="RO":
                for k,lst in stats.items():
                    pooled[k].extend(lst)
            print(cc,len(items),results["countries"][cc]["cascade"]["iou50"],flush=True)
            log.flush()
    results["countries"]["INT8"]=compact(pooled)
    results["static_calls"]=dict(cascade.counts)
    compare_modes(results,old,four,five,previous,phase,folder)
    temporal=make()
    independent=make()
    by_cc=defaultdict(lambda:defaultdict(list))
    for item in stream["labelled"]:
        guard()
        frame=image(v/"raw",item["file"],item["sha"])
        rows=by_cc[item["country"]]
        rows["temporal"].append((item["gt"],temporal.detect(frame,source=item["source"],seconds=item["t"])))
        rows["spatial"].append((item["gt"],independent.detect(frame)))
    for cc,rows in by_cc.items():
        stats=compact(rows)
        refs={"production":stats["spatial"]}
        for key,data in previous.items():
            refs[key]=data["temporal"][cc]["temporal"]
        _,failed=compare(stats["temporal"],refs)
        failed=[reason.replace("production.","spatial.") for reason in failed]
        results["temporal"][cc]=dict(stats,failed=failed,frames=len(rows["temporal"]))
    results["temporal_baseline_calls"]=dict(independent.counts)
    results.update(temporal_calls=dict(temporal.counts),missing_temporal=sorted(set(held)-set(by_cc)),
                   peak_reserved_mib=torch.cuda.max_memory_reserved()>>20,
                   predictions=digest(folder/"predictions.jsonl"))
    if phase=="trt":
        ref=root/"rc7/predictions.jsonl"
        if previous["rc7"]["student"]!=spec["student"] or digest(ref)!=previous["rc7"]["predictions"]:
            raise ValueError("TensorRT comparison scope")
        counts=dict(paired=0,different=0)
        with ref.open() as left,(folder/"predictions.jsonl").open() as right:
            for a,b in zip(map(json.loads,left),map(json.loads,right)):
                if a["sha"]!=b["sha"]:
                    raise ValueError("unpaired inference")
                counts["paired"]+=1
                matched=list(pairs(a["hits"],b["hits"],.95))
                if (len(matched)!=len(a["hits"]) or len(matched)!=len(b["hits"])
                        or any(x["tsr_class"]!=y["tsr_class"] or abs(x["score"]-y["score"])>.02 for x,y,_ in matched)):
                    counts["different"]+=1
        if counts["paired"]!=len(ids):
            raise ValueError("missing parity frames")
        results["parity"]=counts
    write(folder/"report.json",results)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=["rc6","rc7","trt"])
    for k in ("v3","rc4","rc5","root"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    roots=[local_root(d) for d in (a.v3,a.rc4,a.rc5,a.root)]
    out=roots[-1]/a.phase
    out.mkdir()
    config(out)
    import torch
    with training_lease(),torch.inference_mode():
        run(a.phase,*roots,out)
