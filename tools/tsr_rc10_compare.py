"""Paired audit, keeping the old per-box denominator and all disputed annotations."""
import json
from collections import Counter,defaultdict
from tsr_rc10_scope import HOME,ROOT,B,checked,require,digest,encode,VERSION
from tsr_rc10_data import SCOPE
from tsr_rc10_detector import MEDIUM
from tsr_rc8_eval import (enriched,select,assess,summarize,REGIONS,regressions,write_table,
                          group_sizes,PANELS,NEGATIVE,labels,candidates,raw)
from tsr_rc8_forward import CONTROL

Y=ROOT/"tsr-single-rc9-20261227/trial1"
P=ROOT/"priority-rc9-1228"


def gates(current,refs):
    reasons=regressions(current,refs)
    for level in ("localized","iou75","iou85"):
        for field in ("p","r"):
            score=current[level][field]
            if level=="localized" and (score is None or score<=.90):
                reasons.append("target.localized."+field)
            for code,ref in refs.items():
                before=ref[level][field]
                if score is None or before is None or score<before:
                    reasons.append(code+"."+level+"."+field)
    return reasons


def compare(key,folder,pin,face,out):
    run=json.loads((P/"progress.json").read_bytes())
    prior=Y/"comparison"
    audit=json.loads(checked(prior,"report.json",run["report"]))
    require(run["stage"]=="review_required" and audit["panels"]==PANELS and
            audit["registry"]["rc9"]["weight"]==MEDIUM and not audit["approved"] and
            all(audit["registry"][k]["weight"]==CONTROL[k][0] for k in ("production","rc4","v3")),
            "unverified comparison")
    scope=json.loads(checked(HOME/"scope1","ready.json",SCOPE))
    tagged={g["sha"]:g for g in map(json.loads,checked(HOME/"scope1","external.jsonl",scope["external"]).splitlines())}
    det,feat=folder/"raw",folder/"features"
    policy=folder/"policy/policy.json"
    state=json.loads(policy.read_bytes())
    require(state["data"]=="calibration" and state["background"]==NEGATIVE and state["panels"]==PANELS
            and state["face"]==face and state["features"]==digest(feat/"ready.json")
            and state["detector"]==digest(det/"ready.json") and state["choice"]["empty"]==85,"policy mismatch")
    results={}
    details={}
    blocked=defaultdict(list)
    notes=defaultdict(Counter)
    for panel in ("native","site","external"):
        rows=list(map(json.loads,checked(prior,panel+"-paired.jsonl",audit["details"][panel]).splitlines()))
        items=enriched(B,feat,panel,det,face)
        preds=list(raw(det,B,[panel],key,pin,"tiles"))
        require(len(rows)==len(items)==len(preds)>0,"missing frames")
        for row,(ref,hits),(_,_,prediction) in zip(rows,items,preds):
            require(row["sha"]==ref["sha"]==prediction["sha"] and row["labels"]==ref["labels"]
                    and row["country"]==ref["country"],"changed truth")
            row[key+"_raw"]=assess(row["labels"],candidates(prediction["primary"],.35))
            row[key]=assess(row["labels"],select(hits,state["choice"]["params"],pin))
            if panel=="external":
                objects=tagged[row["sha"]]["objects"]
                require([o["box"] for o in objects]==row["labels"]["front"],"scope mismatch")
                counts=notes[row["country"]]
                for obj in objects:
                    role=obj["role"]
                    counts[role]+=1
                    for code in ("production","rc9_front",key):
                        if obj["box"] in row[code]["missed"]:
                            counts[role+"_"+code+"_miss"]+=1
        path=out/(panel+"-paired.jsonl")
        with path.open("xb") as f:
            for row in rows:
                f.write(encode(row))
        details[panel]=digest(path)
        results[panel]={}
        for cc,refs in audit["test"][panel].items():
            subset=[r for r in rows if (r["country"]!="RO" if cc=="INT8" else r["country"]==cc)]
            require(subset and len(subset)==refs["production"]["frames"],"country drift")
            target=dict(refs)
            for code in (key,key+"_raw"):
                target[code]=summarize(subset,code)
                target[code]["sizes"]=group_sizes(subset,code)
            results[panel][cc]=target
            for msg in gates(target[key],refs):
                blocked[cc].append(panel+"."+msg)
        if panel!="site":
            require(set(results[panel])==set(REGIONS),"missing countries")
    for cc in REGIONS:
        blocked[cc].append("manual_fleet_acceptance_required")
    result=dict(version=VERSION,arm=key,weight=pin,prior=run["report"],face=face,
                policy=digest(policy),scope=SCOPE,disputed=notes,countries=write_table(results,out),
                test=results,details=details,blockers=blocked,approved=[],validation_only=True)
    (out/"report.json").write_bytes(encode(result))
