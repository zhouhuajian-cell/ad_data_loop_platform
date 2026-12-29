"""Cold detector parity check. Does not read or update any inference cache."""
from pathlib import Path
import argparse
import sys
from collections import Counter

from tsr_p0_scan import PLATFORM, digest, read, atomic, MODEL
from tsr_p0_engine import session


def verify(scan, suppress, limit):
    meta=read(scan/"snapshot.json")
    complete=read(scan/"complete.json")
    if meta["model"]!=MODEL or complete["snapshot"]!=meta["id"]:
        raise ValueError("snapshot mismatch")
    strata=("negative","small","aspect","shape","candidate","multi")
    groups={k:[] for k in strata}
    for name,sha in sorted(complete["parts"].items()):
        path=scan/name
        if digest(path.read_bytes())!=sha:
            raise ValueError("changed source manifest")
        for r in read(path):
            if r["state"]=="excluded" or r["sha256"] in suppress:
                continue
            key="multi" if sum(h["usable"] for h in r.get("hits",[]))>1 else r["state"]
            groups[key].append(r)
    result={}
    sys.path.append(str(PLATFORM))
    with session() as engine:
        for key in strata:
            measures=Counter()
            selected=sorted(groups[key],key=lambda r:digest(("cold1"+r["sha256"]).encode()))[:limit]
            for r in selected:
                hits,_=engine.rc.infer(r["path"],r["sha256"])
                before=sorted((h["box"],h["score"]) for h in r.get("hits",[]))
                after=sorted((h["bbox"],h["conf"]) for h in hits if h["conf"]>=meta["cut"])
                measures["frames"]+=1
                measures["cached_boxes"]+=len(before)
                measures["fresh_boxes"]+=len(after)
                measures["same_frame_outcome"]+=bool(before)==bool(after)
                measures["same_boxes"]+=[x[0] for x in before]==[x[0] for x in after]
                measures["exact"]+=before==after
                if [x[0] for x in before]==[x[0] for x in after]:
                    for (_,old),(_,new) in zip(before,after):
                        measures["max_abs_score_shift"]=max(measures["max_abs_score_shift"],abs(old-new))
                        measures["shift_gt_1e_4"]+=abs(old-new)>1e-4
            result[key]=dict(measures)
            print(key,result[key],flush=True)
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("scan",type=Path)
    ap.add_argument("suppress",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("--limit",type=int,default=10)
    args=ap.parse_args()
    if args.output.exists() or args.limit<1:
        raise ValueError("use a new output path and positive per-stratum count")
    result=verify(args.scan,set(read(args.suppress)),args.limit)
    atomic(args.output,result)
