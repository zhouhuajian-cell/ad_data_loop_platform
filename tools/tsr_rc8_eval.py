"""Paired RC8 calibration, blocked evaluation, and per-country first-stage diagnostics."""
import argparse
from collections import Counter, defaultdict
import csv
import itertools
import json
from pathlib import Path
import time
import numpy as np

from tsr_rc3_local import local_root
from tsr_rc4_full import encode
from tsr_rc4_tiles import COUNTRIES, checked
from tsr_country import digest
from tsr_acceptance import metric,pairs
from tsr_mining import candidates
from tsr_rc8 import POLICY, confidence
from perception_engine import sign_front_evidence as attach, recover_sign_fronts as select
from tsr_rc8_gt import VERSION, new_dir
from tsr_rc8_forward import PANELS, NEGATIVE, backgrounds, samples, image
from tsr_rc8_features import encoder
from tsr_rc8_face import checked_heads
from tsr_training_guard import training_lease
from tsr_native_replay import assess,summarize

REGIONS=(*COUNTRIES,"RO","INT8")
SCRIPT=Path(__file__).resolve()


def raw(folder, base, panels, code, weight, mode):
    status=json.loads((folder/"ready.json").read_bytes())
    if (status["code"]!=code or status["weight"]!=weight or status["version"]!=VERSION
            or status["panels"]!=PANELS or status["mode"]!=mode or not status["validation_only"]
            or status["approved"]):
        raise ValueError("control signature mismatch")
    for panel in panels:
        meta=status["outputs"][panel]
        rows=checked(folder,panel+".jsonl",meta["sha"])
        if len(rows.splitlines())!=meta["count"]:
            raise ValueError("count mismatch")
        streams=(samples(base,[panel]),map(json.loads, rows.splitlines()))
        for row,record in itertools.zip_longest(*streams):
            if row is None or record is None or row[1]!=record["sha"]:
                raise ValueError("image order drift")
            yield panel,row[2],record


def descriptors(base,v,detector,face,face_pin,out,cpu):
    import torch
    import cv2
    torch.set_num_threads(1 if cpu else 2)
    cv2.setNumThreads(1)
    from contextlib import nullcontext
    params=checked_heads(face,face_pin)
    run=json.loads((detector/"ready.json").read_bytes())
    if cpu and set(run["outputs"])!={"calibration"}:
        raise ValueError("CPU pilot can only access calibration")
    if not cpu and (run.get("background")!=NEGATIVE or "surround" not in params):
        raise ValueError("missing background check or context weights")
    if cpu==torch.cuda.is_available():
        raise RuntimeError("unexpected compute device")
    state=dict(version=VERSION,detector=digest(detector/"ready.json"),face=face_pin,
               panels=PANELS,validation_only=True,approved=[],outputs={},script=digest(SCRIPT))
    with nullcontext() if cpu else training_lease():
        if not cpu:
            if torch.cuda.mem_get_info()[0]>>20<8500:
                raise RuntimeError("GPU busy")
            torch.cuda.set_per_process_memory_fraction(.36)
        net=encoder("cpu" if cpu else "cuda")
        for split in ("calibration","background","site","native","external"):
            if split not in run["outputs"]:
                continue
            begin=time.monotonic()
            count=0
            f=out/(split+".jsonl")
            with f.open("xb") as log:
                batch=[]
                def flush():
                    if not batch:
                        return
                    for r in attach(batch,net,params):
                        log.write(encode(r))
                    batch.clear()
                for _,path,r in raw(detector,base,[split],run["code"],run["weight"],"tiles"):
                    batch.append((image(path,r["sha"],(base,v)), r))
                    count+=1
                    if count%250==0:
                        print(split,count,round(time.monotonic()-begin,2),flush=True)
                    if len(batch)>=8:
                        flush()
                    if not cpu and count%32==1 and torch.cuda.mem_get_info()[0]>>20<3200:
                        raise RuntimeError("insufficient verifier reserve")
                flush()
            state["outputs"][split]=dict(digest=digest(f),frames=count,seconds=time.monotonic()-begin)
            print(split,state["outputs"][split],flush=True)
        state["peak_mib"]=0 if cpu else torch.cuda.max_memory_reserved()>>20
    (out/"ready.json").write_bytes(encode(state))


def labels(base, panel):
    if panel=="background":
        return backgrounds(base)
    manifest=json.loads(checked(base,"panels1/panels.json",PANELS))
    return list(map(json.loads,checked(base,"panels1/"+panel+".jsonl",manifest["panels"][panel]).splitlines()))


def enriched(base,folder,panel,detector,face_pin):
    info=json.loads((folder/"ready.json").read_bytes())
    if (info["version"]!=VERSION or info["detector"]!=digest(detector/"ready.json")
            or info["panels"]!=PANELS or info["face"]!=face_pin or info["approved"]):
        raise ValueError("verifier input signature mismatch")
    meta=info["outputs"][panel]
    items=list(map(json.loads,checked(folder,panel+".jsonl",meta["digest"]).splitlines()))
    refs=labels(base,panel)
    if len(items)!=len(refs) or any(g["sha"]!=r["sha"] for g,r in zip(refs,items)):
        raise ValueError("annotation alignment")
    return [(g,r["hits"]) for g,r in zip(refs,items)]


def front_pairs(g,h):
    return pairs([dict(box=b) for b in g["labels"]["front"]],h,.50)


def calibration(rows):
    if not rows or any(g["country"]=="RO" for g,_ in rows):
        raise ValueError("calibration scope")
    n=sum(len(g["labels"]["front"]) for g,_ in rows)
    if not n:
        raise ValueError("empty calibration targets")
    # Scores are monotonic in the threshold. Match once per ordering and accumulate.
    trials=[]
    views=(0.,.20,.40) if all("surround_score" in h for _,hh in rows for h in hh) else (0.,)
    for support,face,tile,surround in itertools.product((0.,.4,.8),(.0,.25,.50,.75,1.0),(0.,.4,.9),views):
        settings=dict(version=POLICY,support=support,face=face,isolated_tile=tile,surround=surround)
        tp=[]
        fp=[]
        empty=[]
        for g,h in rows:
            scored=[dict(v,score=confidence(v,settings)) for v in h]
            if not g["labels"]["front"]:
                empty.append(max((v["score"] for v in scored),default=0.))
            found={id(v) for _,v,_ in front_pairs(g,scored)}
            for v in scored:
                (tp if id(v) in found else fp).append(v["score"])
        good=np.sort(tp)
        bad=np.sort(fp)
        for cut in (.06,.08,.10,.12,.15,.18,.20,.22,.25,.28,.30,.32,.35,.38,.40,.45,.50,.55,.60,.65,.70,.75,.80,.85):
            a=len(good)-int(good.searchsorted(cut))
            b=len(bad)-int(bad.searchsorted(cut))
            if not a:
                continue
            m=metric(a,b,n-a)
            t=dict(settings,cut=cut)
            # Rank by bottleneck with a secondary preference for higher joint P and R.
            alarms=sum(z>=cut for z in empty)
            value=min(m["p"],m["r"])+.10*(m["p"]+m["r"])-.08*alarms/max(1,len(empty))
            trials.append(dict(params=t,measured=m,objective=value,background_fp=alarms,empty=len(empty)))
    if not trials:
        raise ValueError("no valid operating point")
    return max(trials,key=lambda t:t["objective"]),trials


def calibrate(base,detector,features,face_pin,out):
    rows=enriched(base,features,"calibration",detector,face_pin)
    if len(rows)!=475 or sum(len(g["labels"]["front"]) for g,_ in rows)!=2739:
        raise ValueError("unregistered calibration input")
    signature=json.loads((detector/"ready.json").read_bytes())
    if signature["code"] in ("rc5","rc8","rc9","rc10m","rc10l"):
        if signature.get("background")!=NEGATIVE or signature["device"]!="gpu":
            raise ValueError("missing background signature")
        rows+=enriched(base,features,"background",detector,face_pin)
        if len(rows)!=560 or len({r["sha"] for r,h in rows})!=560:
            raise ValueError("calibration overlaps")
    elif signature["code"]!="early":
        raise ValueError("unregistered calibration model")
    choice,trials=calibration(rows)
    payload=out/"sweep.json"
    payload.write_bytes(encode(trials))
    checked_tp=0
    count=0
    for g,h in rows:
        filtered=select(h,choice["params"],"calibration")
        count+=len(filtered)
        checked_tp+=sum(1 for m in front_pairs(g,filtered))
    if choice["measured"]!=metric(checked_tp,count-checked_tp,2739-checked_tp):
        raise ValueError("threshold confirmation mismatch")
    state=dict(version=VERSION,detector=digest(detector/"ready.json"),features=digest(features/"ready.json"),
               background=signature.get("background"),
               face=face_pin,panels=PANELS,method=digest(SCRIPT),data="calibration",choice=choice,
               trials=digest(payload),approved=[],validation_only=True)
    (out/"policy.json").write_bytes(encode(state))
    print(choice,digest(out/"policy.json"))


def thresholds(row):
    return [row[k][m] for k in ("iou50","frame") for m in ("p","r")]


def regressions(target,refs):
    reasons=[]
    for level,field in itertools.product(("iou50","frame"),("p","r")):
        val=target[level][field]
        if val is None or val<=.90:
            reasons.append("target."+level+"."+field)
        for code,base in refs.items():
            a,b=target[level],base[level]
            if a["tp"]+a["fn"]!=b["tp"]+b["fn"]:
                raise ValueError("ground truth denominator changed")
            if val is None or b[field] is None or val<b[field]:
                reasons.append(code+"."+level+"."+field)
    return reasons


def group_sizes(rows,branch):
    answer={}
    for lo,hi in ((0,24),(24,48),(48,100000)):
        n=miss=0
        for r in rows:
            for box in r["labels"]["front"]:
                if lo<=min(box[2]-box[0],box[3]-box[1])<hi:
                    n+=1
                    miss+=int(box in r[branch]["missed"])
        answer[str(lo)]=dict(boxes=n,missed=miss,recall=1-miss/n if n else None)
    return answer


def write_table(results,out):
    table=out/"countries.csv"
    with table.open("x",newline="",encoding="utf-8-sig") as f:
        writer=csv.writer(f)
        writer.writerow(["panel","country","model","frames","negative_frames","level","tp","fp","fn",
                         "precision","recall","ad_fp","back_fp","matched_iou","w_ratio","h_ratio"])
        for split,countries in results.items():
            for cc,models in countries.items():
                for name,row in models.items():
                    for level in ("iou50","frame","localized","iou75","iou85"):
                        m=row[level]
                        writer.writerow([split,cc,name,row["frames"],row["empty"],level,
                                         *(m[k] for k in ("tp","fp","fn","p","r")),
                                         row["ad_fp"] if split=="native" else None,
                                         row["rear_fp"] if split=="native" else None,
                                         row["mean_iou_matched"],row["width_ratio"],row["height_ratio"]])
    return digest(table)


def compare(base,panels,controls,detectors,features,policies,face_pin,out,prior=None):
    target="rc8_front"
    version=VERSION
    if prior is not None:
        from tsr_rc9_detector import VERSION as version
        target="rc9_front"
        if set(detectors)!={"rc5","rc8","rc9"} or prior["face"]!=face_pin or prior["approved"]:
            raise ValueError("missing matched RC8 control")
    registry={}
    for key,(src,pin) in controls.items():
        status=json.loads((src/"ready.json").read_bytes())
        if status["mode"]!="baseline" or status["weight"]!=pin:
            raise ValueError("invalid control")
        registry[key]=dict(weight=pin,script=status["source"],outputs=digest(src/"ready.json"))
    for key,(src,pin) in detectors.items():
        state=json.loads((policies[key]/"policy.json").read_bytes())
        method=digest(SCRIPT)
        if prior is not None and key!="rc9":
            method=prior["script"]
            if method!="c0bb8bd31f72a386d1ce23cfc4a0bd8bb2549669f69199a8313aa2aaf8b8470b":
                raise ValueError("different reference calibration implementation")
        if key=="rc9" and json.loads((src/"ready.json").read_bytes()).get("detector_version")!=version:
            raise ValueError("missing single-class detector")
        if (state["features"]!=digest(features[key]/"ready.json") or state["data"]!="calibration"
                or state["detector"]!=digest(src/"ready.json") or state["face"]!=face_pin
                or state["panels"]!=PANELS or state["method"]!=method
                or state.get("background")!=NEGATIVE or state["choice"]["empty"]!=85):
            raise ValueError("unbound operating point")
        registry[key]=dict(weight=pin,features=state["features"],outputs=state["detector"],
                           policy=digest(policies[key]/"policy.json"),choice=state["choice"])
    if prior is not None and {k:v for k,v in registry.items() if k!="rc9"}!=prior["registry"]:
        raise ValueError("reference identities changed")
    results={}
    blockers=defaultdict(list)
    details={}
    branches=list(controls)+[code+suffix for code in detectors for suffix in ("","_1152","_front")]
    for panel in panels:
        references=labels(base,panel)
        out_rows=[dict(name=g.get("name",g["country"]+str(i)),country=g["country"],sha=g["sha"],
                       labels=g["labels"]) for i,g in enumerate(references)]
        for code,(folder,pin) in {**controls,**detectors}.items():
            is_base=code in controls
            mode="baseline" if is_base else "tiles"
            it=raw(folder,base,[panel],code,pin,mode)
            for row,(_,_,run) in zip(out_rows,it):
                if row["sha"]!=run["sha"]:
                    raise ValueError("source mismatch")
                row[code]=assess(row["labels"],candidates(run["primary"],.35))
                if not is_base:
                    row[code+"_1152"]=assess(row["labels"],candidates(run["control"],.35))
            if next(it,None) is not None or not all(code in row for row in out_rows):
                raise ValueError("unaligned control replay")
            if not is_base:
                enriched_rows=enriched(base,features[code],panel,folder,face_pin)
                for row,(ref,hits) in zip(out_rows,enriched_rows):
                    if row["sha"]!=ref["sha"]:
                        raise ValueError("verification order drift")
                    accepted=select(hits,registry[code]["choice"]["params"],pin)
                    row[code+"_front"]=assess(row["labels"],accepted)
        results[panel]={}
        counts=Counter(r["country"] for r in out_rows)
        if panel in ("native","external") and set(counts)!=set(REGIONS)-{"INT8"}:
            raise ValueError("missing country")
        for cc in REGIONS:
            rows=[r for r in out_rows if (r["country"]!="RO" if cc=="INT8" else r["country"]==cc)]
            if not rows:
                continue
            measured=results[panel][cc]={}
            for branch in branches:
                measured[branch]=summarize(rows,branch)
                measured[branch]["sizes"]=group_sizes(rows,branch)
            if cc=="INT8":
                continue
            targets={k:measured[k] for k in (*controls,"rc5","rc4","rc5_front")}
            if prior is not None:
                targets.update(rc8=measured["rc8"],rc8_front=measured["rc8_front"])
            for msg in regressions(measured[target],targets):
                blockers[cc].append(panel+"."+msg)
            for metric_name in ("localized","iou75","iou85"):
                for col in ("p","r"):
                    val=measured[target][metric_name][col]
                    for code,ref in targets.items():
                        old_value=ref[metric_name][col]
                        if val is None or old_value is None or val<old_value:
                            blockers[cc].append(".".join((panel,code,metric_name,col)))
            if panel=="native":
                blockers[cc].append("native.assistant_visual_requires_human_acceptance")
        path=out/(panel+"-paired.jsonl")
        with path.open("xb") as f:
            for r in out_rows:
                f.write(encode(r))
        details[panel]=digest(path)
        print(panel,{k:thresholds(r) for k,r in results[panel]["INT8"].items()},flush=True)
    required=set(REGIONS)-{"INT8"}
    if set(blockers)!=required or set(panels)!={"site","native","external"}:
        raise ValueError("country status incomplete")
    report=dict(version=version,registry=registry,face=face_pin,panels=PANELS,policy=POLICY,
                background=NEGATIVE,countries=write_table(results,out),
                test=results,blockers=blockers,details=details,script=digest(SCRIPT),
                approved=[],validation_only=True)
    (out/"report.json").write_bytes(encode(report))
    print("report",digest(out/"report.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("features","calibrate","compare"))
    p.add_argument("v",type=Path)
    p.add_argument("face",type=Path)
    p.add_argument("face_pin")
    p.add_argument("out",type=Path)
    p.add_argument("--detector",type=Path)
    p.add_argument("--features",type=Path)
    p.add_argument("--run",type=Path)
    p.add_argument("--cpu",action="store_true")
    a=p.parse_args()
    base=local_root(Path.cwd())
    out=new_dir(a.out)
    if a.mode=="features":
        descriptors(base,local_root(a.v),local_root(a.detector),local_root(a.face),a.face_pin,out,a.cpu)
    elif a.mode=="calibrate":
        calibrate(base,local_root(a.detector),local_root(a.features),a.face_pin,out)
    else:
        from tsr_rc8_forward import CONTROL
        run=local_root(a.run)
        locked=json.loads((run/"checkpoints.json").read_bytes())
        codes=("rc5","rc8")
        compare(base,["native","external","site"],
            {k:(base/f,CONTROL[k][0]) for k,f in (("production","prod1"),("rc4","rc4a"),("v3","v3a"))},
            {k:(run/(k+"-raw"),locked[k]) for k in codes},
            {k:run/(k+"-features") for k in codes},
            {k:run/(k+"-calibration") for k in codes},a.face_pin,out)
