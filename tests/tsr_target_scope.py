"""Separate all-sign localization, target localization, type and accepted type on the same frames."""
from collections import defaultdict,Counter
from pathlib import Path
import json
import argparse
import sys
tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_acceptance import pairs,metric
from tsr_rc3_local import local_root
from tsr_country import digest


def breakdown(rows,mode):
    counts=Counter()
    detail=defaultdict(Counter)
    for r in rows:
        truth,hits=r['gt'],r[mode]
        matched={id(g):d for g,d,_ in pairs(truth,hits,.5)}
        for obj in truth:
            code=obj['code']
            hit=matched.get(id(obj))
            reason=('no_box' if not hit else 'other' if hit['code']=='Other' else
                    'wrong_class' if hit['code']!=code else 'low_score' if hit['confidence']<.70 else 'accepted')
            if code=="Other":
                counts["other_gt"]+=1
                counts["other_located"]+=bool(hit)
                continue
            counts[reason]+=1
            detail[code][reason]+=1
        counts["frames"]+=1
        counts['predicted']+=sum(d['code']!='Other' and d["confidence"]>=.7 for d in hits)
    def measure(c):
        total=sum(c[k] for k in ("no_box","other","wrong_class","low_score","accepted"))
        return dict(c,n=total,located=total-c["no_box"],localization_r=1-c["no_box"]/total if total else None,
                    correct_class=c["accepted"]+c["low_score"],accepted=c["accepted"],
                    accepted_r=c["accepted"]/total if total else None)
    return dict(funnel=measure(counts),per_class={k:measure(c) for k,c in detail.items()})


def run(folder):
    meta=json.loads((folder/"joint.json").read_bytes())
    if meta['thresholds']!=[.35,.7] or not meta['diagnostic_only']:
        raise ValueError("unexpected evaluation")
    records=defaultdict(list)
    used=set()
    for r in map(json.loads,(folder/"evidence.jsonl").read_bytes().splitlines()):
        if r['sha'] in used:
            raise ValueError("duplicate evaluation frame")
        records[r['country']].append(r)
        used.add(r['sha'])
    result=dict(input=digest(folder/"evidence.jsonl"),countries={},diagnostic_only=True,
                missing=sorted(set(meta["countries"])-set(records)))
    combined=[]
    for cc,rows in records.items():
        combined.extend(rows)
        for mode in ("before","after"):
            entry=breakdown(rows,mode)
            summary=meta["countries"][cc][mode]
            if entry["funnel"]["n"]!=summary["classified"]["tp"]+summary["classified"]["fn"]:
                raise ValueError("different target denominator")
            result["countries"].setdefault(cc,{})[mode]=dict(entry,official=summary["classified"])
    for mode in ("before","after"):
        totals={k:sum(r[mode]["official"][k] for r in result["countries"].values()) for k in ("tp","fp","fn")}
        result[mode]=dict(breakdown(combined,mode),official=metric(**totals))
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    result=run(local_root(a.folder))
    with (local_root(Path.cwd())/"target-scope.json").open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
    for name in ("before","after"):
        print(name,result[name]["funnel"],result[name]["official"])
