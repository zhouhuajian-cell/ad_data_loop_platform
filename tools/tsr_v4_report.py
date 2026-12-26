"""Summarise the frozen operating point; diagnostic reports cannot grant production access."""
from pathlib import Path
from collections import Counter
import sys
import json
import numpy as np

from tsr_country import Release, digest, checked
from tsr_v4 import select
from tsr_v4_train import read, TEST_PIN
from tsr_size_report import geometry
from tsr_acceptance import pairs, blockers, score
from tsr_mining import iou

BASELINES=("production","v1","v2","v3","v3_rc2")


def localization(rows):
    out={}
    for label,proposals in rows.items():
        common={}
        for i,(truth,hits) in enumerate(proposals):
            ids={id(t):j for j,t in enumerate(truth)}
            for obj,hit,overlap in pairs(truth,hits,.5):
                l,t,r,b=obj["box"]
                x,y,u,z=hit["box"]
                common[i,ids[id(obj)]]=[abs((u-x)/(r-l)-1),abs((z-y)/(b-t)-1),
                                        np.hypot(x+u-l-r,y+z-t-b)/2,
                                        (abs(l-x)+abs(r-u)+abs(t-y)+abs(b-z))/4,overlap]
        out[label]=common
    keys=set.intersection(*(set(x) for x in out.values()))
    return dict(common=len(keys),columns=["width","height","center_px","edge_px","IoU"],
                means={k:np.mean([d[j] for j in sorted(keys)],0).tolist() if keys else None
                       for k,d in out.items()})


def report(v,manifest,previous):
    release=Release(manifest,manifest.parent.name,evaluation=True)
    root=Path("review")/release.pin
    policy=read(checked(release.root,release.data["v4"]["policy"]))
    test=v/"holdout-all/test.json"
    if digest(test)!=TEST_PIN:
        raise ValueError("test changed")
    test=read(test)
    live=read(root/"scores.json")
    if live["release"]!=release.pin or live["test"]!=TEST_PIN:
        raise ValueError("candidate mismatch")
    out=dict(release=release.pin,test=TEST_PIN,policy=policy,diagnostic_only=True,approved=[],countries={})
    before=Path(previous)
    prior=read(before/"diagnostic.json")
    if prior["test"]!=TEST_PIN or prior["release"]!=policy["previous_release"]:
        raise ValueError("RC1 mismatch")
    out["previous_release"]=prior["release"]
    legacy_policy=read(before.parents[1]/"policy.json")
    old_versions={}
    for name,folder,pin in [
        ("v4_rc2","v4-rc2-20261226","4c73d9820fa0f7687eb28acb3a384a99a1599b5bb8956645cc9e2597a1d899b5"),
        ("v4_rc21","v4-rc2.1-20261226","f03f2c997719517ccab5e535277902ffa1e22177eccda465c25387332041229f")]:
        directory=before.parents[2]/folder/"review"/pin
        summary=read(directory/"diagnostic.json")
        if summary["release"]!=pin or summary["test"]!=TEST_PIN:
            raise ValueError("old test mismatch")
        old_versions[name]=(directory,summary)
    rows={}
    for cc,items in test.items():
        views={k:[] for k in (*BASELINES,"v4_rc1",*old_versions,"added","verified","v4","auto_front","review_only")}
        proposals=read(root/(cc+".json"))
        truth={r["sha"]:r["objects"] for r in items}
        if set(proposals)!=set(truth):
            raise ValueError("candidate coverage gap")
        for name in BASELINES:
            record=read(v/(name+".json"))
            if record["test"]!=TEST_PIN or record["policy"]!="primary-only-960-0.35":
                raise ValueError("baseline mismatch")
            pred=read(v/(name+"-"+cc+".json"))
            if set(pred)!=set(truth):
                raise ValueError("baseline coverage gap")
            views[name]=[(g,pred[k]) for k,g in truth.items()]
        for name,(directory,summary) in old_versions.items():
            historical=read(directory/(cc+".json"))
            if set(historical)!=set(truth):raise ValueError("baseline frame set mismatch")
            views[name]=[(g,[h for h in historical[k] if h["decision"]=="front"]) for k,g in truth.items()]
            metrics=geometry(views[name])
            if any(metrics[m]!=summary["automatic"][cc][m] for m in ("iou50","frame","iou75","iou85")):
                raise ValueError("previous automatic metrics changed")
        old=read(before/(cc+".json"))
        if set(old)!=set(truth):
            raise ValueError("incomplete RC1 replay")
        for j,(key,g) in enumerate(truth.items()):
            prior_hits=[h for h in old[key] if h["face_kind"]=="front" and
                        h["face_margin"]>=legacy_policy["detail_margin" if h.get("detail") else "primary_margin"]]
            views["v4_rc1"].append((g,prior_hits))
            raw=proposals[key]
            if ([h["detector_box"] for h in raw if not h.get("detail")]!=
                    [h["box"] for h in views["v3"][j][1]]):
                raise ValueError("V3 raw mismatch")
            surviving=select(raw,policy)
            views["added"].append((g,[dict(h,box=h["detector_box"]) for h in raw]))
            views["verified"].append((g,[dict(h,box=h["detector_box"]) for h in surviving]))
            views["v4"].append((g,surviving))
            views["auto_front"].append((g,select(raw,policy,include_review=False)))
            views["review_only"].append((g,[h for h in surviving if h["decision"]=="review"]))
        if score(views["v4_rc1"])["iou50"]!=prior["countries"][cc]["iou50"]:
            raise ValueError("RC1 metrics changed")
        rows[cc]=views
    rows["INT8"]={k:[p for cc in test if cc!="RO" for p in rows[cc][k]] for k in views}
    for cc,views in rows.items():
        g=views["v4"]
        stats={name:geometry(pred) for name,pred in views.items()}
        if cc!="INT8" and stats["v4"]["iou50"]!=live["countries"][cc]["iou50"]:
            raise ValueError("SDK parity")
        item=dict(route="v4",frames=len(g),positive=sum(bool(t) for t,_ in g),
                  negative=sum(not t for t,_ in g),independent=True,diagnostic_only=True,
                  active=stats["production"],simulation_accepted=False,**stats)
        if cc!="INT8" and (stats["auto_front"]["iou50"]!=live["automatic"][cc]["iou50"]
                or stats["auto_front"]["frame"]!=live["automatic"][cc]["frame"]):
            raise ValueError("automatic branch mismatch")
        item["blockers"]=blockers(dict(item,v4=stats["auto_front"],graded=True,scope="auto_front",version=policy["version"]))
        item["target_misses"]=[level+"."+k for level in ("iou50","frame") for k in ("p","r")
                               if (stats["auto_front"][level][k] or 0)<=.90]
        item["review_frames"]=sum(bool(h) for _,h in views["review_only"])
        item["review_boxes"]=sum(len(h) for _,h in views["review_only"])
        item["review_tp"]=sum(h["decision"]=="review" for gt,hits in g for _,h,_ in pairs(gt,hits,.5))
        item["paired"]=localization({name:views[name] for name in ("v3","v4")})
        item["edges"]=localization({name:views[name] for name in ("verified","v4")})
        item["details"]=sum(bool(h.get("detail")) for _,hits in g for h in hits)
        item["detail_tp"]=sum(bool(h.get("detail")) for gt,hits in g for _,h,_ in pairs(gt,hits,.5))
        item["adjusted"]=sum(h["edge_adjusted"] for _,hits in g for h in hits)
        out["countries"][cc]=item
        print(cc,item["v4"]["iou50"],item["v4"]["frame"])
    if (root/"diagnostic.json").exists():
        diag=read(root/"diagnostic.json")
        if diag["release"]!=release.pin:
            raise ValueError("diagnostic mismatch")
        ro=read(v/"diagnostic.json")
        if ro["v2_error_sample"]!=digest(v/"ro-diagnostic.json"):
            raise ValueError("RO sample drift")
        old=ro["ro_v2_proposal_retention"]
        new=diag["ro_retention"]
        if any(new.get(k)!=x for k,x in old.items() if k.endswith("_base")):
            raise ValueError("sample mismatch")
        bysha=read(v/"ro-diagnostic.json")
        extra=Counter()
        seen=set()
        with (root/"ro.jsonl").open() as f:
            for line in f:
                key,raw=json.loads(line)
                if key in seen:
                    raise ValueError("duplicate RO frame")
                seen.add(key)
                for ref in bysha[key]["refs"]:
                    prefix=ref["subset"]+"_"+ref["kind"]
                    extra[prefix+"_base"]+=1
                    extra[prefix+"_retained"]+=int(any(h["decision"]=="front" and
                            iou(ref["box"],h["box"])>=.50 for h in raw))
        if seen!=set(bysha):
            raise ValueError("missing RO diagnostic frames")
        if extra!=Counter(diag["ro_automatic"]):
            raise ValueError("RO automatic mismatch")
        out.update(gpu=diag["gpu"],seconds=diag["seconds"],total=diag["frames"],
                   ro=dict(v3=old,v3_rc2=read(v/"refine/ro-retention.json"),v4_rc1=prior["ro_retention"],v4_rc21=old_versions["v4_rc21"][1]["ro_automatic"],v4=new,auto_front=extra))
    (root/"report.json").write_text(json.dumps(out,indent=2))
    return out


if __name__=="__main__":
    report(Path(sys.argv[1]),Path(Path('candidate.txt').read_text()),Path(sys.argv[2]))
