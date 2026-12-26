"""Produce an unattended local detector report. Never promote models or submit jobs."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import tempfile
import time
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS, COUNTRIES
from tsr_acceptance import metric

REGIONS=(*COUNTRIES,"RO","INT8")
METRICS=[(level,k) for level in ("iou50","frame","iou75","iou85") for k in ("p","r")]


def atomic(dest,content):
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as file:
        file.write(content)
    Path(file.name).replace(dest)


def document(dest,record):
    atomic(dest,json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2).encode())


def read(file):
    return json.loads(file.read_bytes())


def values(item,reference):
    results=[]
    for level,k in METRICS:
        row=item[level]
        counts=[row[m] for m in ("tp","fp","fn")]
        if any(type(n)!=int or n<0 for n in counts):
            raise ValueError("invalid confusion counts")
        actual=metric(*counts)[k]
        if actual!=row[k]:
            raise ValueError("inconsistent score")
        target=reference[level]
        if row["tp"]+row["fn"]!=target["tp"]+target["fn"]:
            raise ValueError("changed ground truth denominator")
        results.append(actual)
    return results


def compare(item,references):
    stats=values(item,references["production"])
    result=[]
    for score,(level,key) in zip(stats[:4],METRICS[:4]):
        if score is None or score<=.90:
            result.append("target."+level+"."+key)
    for name,reference in references.items():
        for val,base,(level,key) in zip(stats,values(reference,references["production"]),METRICS):
            if val is None or base is None or val<base:
                result.append(name+"."+level+"."+key)
    return stats,result


def report(root,ref,experiments,out):
    rows=[]
    result={}
    for cc in REGIONS:
        base=ref['countries'][cc]
        refs={k:base[k] for k in ("production","v1","v2","v3","v3_rc2","v4_rc1","v4_rc2","v4_rc21","auto_front")}
        result[cc]={}
        branches=dict(production=base["production"],v3=base["v3"],rc3=base["auto_front"])
        for prefix,experiment in experiments.items():
            if experiment["test"]!=PINS["holdout-all/test.json"] or experiment.get("validation_only") is not True:
                raise ValueError("wrong evaluation split")
            for name,item in experiment["countries"][cc].items():
                branches[prefix+"."+name]=item
        for name,item in branches.items():
            stats,failed=compare(item,refs)
            result[cc][name]=dict(rates=stats,failed=failed)
            rows.append([cc,name,*stats,*[item["iou50"][f] for f in ("tp","fp","fn")],
                         "blocked" if failed else "needs independent evidence",",".join(failed)])
    columns=[level+"."+k for level,k in METRICS]
    csvfile=io.StringIO()
    writer=csv.writer(csvfile)
    writer.writerow(["country","branch",*columns,"TP","FP","FN","status","failed comparisons"])
    writer.writerows(rows)
    atomic(out/"detector.csv",csvfile.getvalue().encode("utf-8-sig"))
    return dict(metrics=columns,countries=result,test=ref["test"],release=ref["release"])


def verify_face_scope(directory,paired,face):
    """Legacy filtering reports bind the test through the signed input snapshot."""
    frozen=directory/"freeze.json"
    if digest(frozen)!=face.get("freeze") or digest(paired/"paired.jsonl")!=face.get("proposals"):
        raise ValueError("unbound face replay")
    test=read(frozen)["test"]
    if (test!=PINS["holdout-all/test.json"] or face.get("test",test)!=test
            or read(paired/"paired.json")["test"]!=test):
        raise ValueError("face holdout mismatch")
    return dict(face,test=test)


def snapshot(root,out,jobs):
    path=Path((root/"candidate.txt").read_text().strip())
    if digest(path)!=path.parent.name:
        raise ValueError("base identity mismatch")
    base=read(root/"review"/path.parent.name/"report.json")
    if base["release"]!=path.parent.name or base["test"]!=PINS["holdout-all/test.json"]:
        raise ValueError("changed base report")
    details={}
    errors=[]
    live=False
    for job,unit in jobs.items():
        if not unit.replace("-","").isalnum():
            raise ValueError("bad unit name")
        state=subprocess.check_output(["systemctl","show",unit,"-p","ActiveState","--value"],
                                       text=True,timeout=20).strip()
        details[job]=state
        if state in ("active","activating","deactivating"):
            live=True
        elif state=="failed" or not (root/job).is_file():
            errors.append(job)
    chain=read(root/"run-44/status.json")
    if chain["phase"]=="failed":
        errors.append(chain.get("error","main job failed"))
    status=dict(updated=time.time(),stage=chain["phase"],workers=details,errors=errors,
                approved=[],validation_only=True,complete=False)
    step=root/"run-44/detector/progress.json"
    if step.is_file():
        status["training"]=read(step)
    if not live:
        paths=dict(new="run-44/external/paired.json",face="filter-full/verification.json",rerank="rank-44/ranked.json")
        experiments={k:read(root/p) for k,p in paths.items() if (root/p).is_file()}
        if "face" in experiments:
            experiments["face"]=verify_face_scope(root/"filter-full",root/"run-44/external",experiments["face"])
        if "new" in experiments:
            weight=read(root/"run-44/detector/trained.json")["sha"]
            for x in experiments.values():
                if x.get("detector")!=weight and weight not in x.get("detectors",x.get("weights",[])):
                    raise ValueError("detector hash mismatch")
            status["detector"]=weight
            data=report(root,base,experiments,out)
            document(out/"results.json",dict(data,validation_only=True,approved=[],errors=errors))
        status.update(complete=not errors,stage="failed" if errors else "review_required",
                      reports={f:digest(root/f) for f in jobs if (root/f).is_file()})
    document(out/"status.json",status)
    return live,errors


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--prefix",required=True)
    p.add_argument("--resume-watcher",action="store_true")
    args=p.parse_args()
    root=local_root(args.root)
    if args.output.name in ("",".",".."):
        raise ValueError("new output required")
    dest=local_root(args.output.parent)/args.output.name
    if dest.is_symlink():
        raise ValueError("local output required")
    dest.mkdir(exist_ok=args.resume_watcher)
    local_root(dest)
    if args.resume_watcher and ({f.name for f in dest.iterdir()}!={"status.json"}
                               or read(dest/"status.json")["complete"] is not False):
        raise ValueError("watcher requires incomplete status only")
    jobs={"run-44/external/paired.json":args.prefix+"-all","joint-44/joint.json":args.prefix+"-joint",
          "filter-full/verification.json":args.prefix+"-filtercomplete","rank-44/ranked.json":args.prefix+"-rank"}
    try:
        while True:
            live,errors=snapshot(root,dest,jobs)
            if not live:
                break
            time.sleep(60)
    except Exception as exc:
        document(dest/"status.json",dict(stage="failed",errors=[str(exc)],approved=[],complete=False))
        raise
    if errors:
        raise SystemExit("missing or failed stages: "+str(errors))
