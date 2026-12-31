"""One-shot RC4 -> RC5 succession. No publishing, service reload or scan entry point."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time
import os
from tsr_rc3_local import local_root
from tsr_rc5_detector import VERSION, DATA, SIZES, RESERVE, write, digest, check_manifest
from tsr_rc5_eval import read, baseline

UNITS=("tsr43-all","tsr43-joint","tsr43-filtercomplete","tsr43-rank","tsr43-summary")
LIMIT=5850


def active(name):
    state=subprocess.check_output(["systemctl","show",name,"-p","ActiveState","--value"],
                                  text=True,timeout=15).strip()
    if state not in ("active","activating","deactivating","failed","inactive"):
        raise RuntimeError("unexpected service state "+name+" "+state)
    return state not in ("inactive","failed")


def prior_done(status):
    return (status.get("complete") is True and status.get("stage")=="review_required"
            and status.get("errors")==[] and not status.get("approved")
            and all(v=="inactive" for v in status.get("workers",{}).values())
            and {"run-44/external/paired.json","joint-44/joint.json",
                 "filter-full/verification.json","rank-44/ranked.json"}<=status.get("reports",{}).keys())


def admissible(probe,next_size):
    # Scale the full observed high-water mark by pixel count before the next trial.
    return (not probe["oom"] and probe["min_free_mib"]>=RESERVE and 0<probe["peak_mib"]<=LIMIT
            and probe["peak_mib"]*(next_size/probe["size"])**2<=LIMIT)


def free():
    raw=subprocess.check_output(["nvidia-smi","-i","0","--query-gpu=memory.free",
        "--format=csv,noheader,nounits"],text=True,timeout=15)
    return int(raw.strip())


def record(root,stage,**kw):
    write(root/"status.json",dict(version=VERSION,updated=time.time(),stage=stage,
                                  validation_only=True,approved=[],**kw))


def wait_gpu(root,stage):
    while True:
        try:
            remaining=free()
        except (ValueError,subprocess.SubprocessError):
            remaining=0
        if remaining>=9300:
            return
        record(root,"waiting_memory",next=stage,free_mib=remaining)
        time.sleep(60)


def check_copy(source,train):
    from tsr_rc4_tiles import checked
    meta=check_manifest(source)
    ready=read(train/"ready.json")
    if ready["manifest"]!=meta["manifest_sha"] or ready["small"] or ready["source"]!=DATA:
        raise ValueError("invalid data copy")
    split={"train":set(),"val":set()}
    for line in checked(source,"manifest.jsonl",ready["manifest"]).splitlines():
        row=json.loads(line)
        part=row["split"]
        name=row["name"]
        split[part].add(name)
        for folder,ext,key in (("images",".jpg","image_sha"),("labels",".txt","label_sha")):
            checked(train/"dataset",Path(folder)/part/(name+ext),row[key])
    for part,names in split.items():
        for folder,ext in (("images",".jpg"),("labels",".txt")):
            if {p.name for p in (train/"dataset"/folder/part).iterdir()}!={n+ext for n in names}:
                raise ValueError("unexpected training files")


def run(root,v,rc4,smoke_folder):
    script=Path(__file__).resolve()
    source=script.parent
    data=rc4/"full-gt"
    check_manifest(data)
    scripts={"detector":source/"tsr_rc5_detector.py","evaluation":source/"tsr_rc5_eval.py","queue":script}
    imports=("tsr_country","tsr_training_guard","tsr_acceptance","tsr_mining","tsr_rc4_full",
             "tsr_rc4_summary","tsr_rc4_tiles","tsr_rc4_fit_full","tsr_rc3_local","tsr_v3_mine")
    files=list(scripts.values())+[Path(sys.modules[k].__file__).resolve() for k in imports]
    identity={str(p):digest(p) for p in files}
    def verify_files():
        if any(digest(p)!=h for p,h in identity.items()):
            raise ValueError("code drift during queue wait")
    smoke=read(smoke_folder/"trained.json")
    if (smoke["mode"]!="cpu" or smoke["version"]!=VERSION
            or smoke["pin"]!=digest(smoke_folder/"pin.json")
            or read(smoke_folder/"pin.json")["script"]!=digest(scripts["detector"])
            or smoke["best"]!=digest(smoke_folder/"fit/weights/best.pt")):
        raise ValueError("CPU smoke did not verify this implementation")
    with (root/"queue.json").open("x") as f:
        json.dump(dict(version=VERSION,source=DATA,scripts=identity,rc4=str(rc4),units=UNITS,
                       max_mib=LIMIT,reserve=RESERVE,smoke=smoke["pin"]),f,indent=2)
    while True:
        running=[s for s in UNITS if active(s)]
        preparing=active("tsr45-data")
        record(root,"waiting_rc4",workers=running,preparing=preparing)
        if not preparing and not (root/"train/ready.json").is_file():
            raise RuntimeError("private data preparation failed")
        if not running and not preparing:
            break
        time.sleep(30)
    status=read(rc4/"results-44/status.json")
    if not prior_done(status):
        raise RuntimeError("RC4 had incomplete outputs, check RC4 status")
    for name,key in status["reports"].items():
        if digest(rc4/name)!=key:
            raise ValueError("prior report drift")
    baseline(rc4)
    verify_files()
    record(root,"checking_training_copy")
    check_copy(data,root/"train")
    # Start only after inference workers exit, regardless of the predecessor's scores.
    def start(label,worker,arguments):
        wait_gpu(root,label)
        verify_files()
        record(root,label)
        env=os.environ.copy()
        if env.get("CUDA_VISIBLE_DEVICES") in ("","-1"):
            raise RuntimeError("GPU not visible")
        with (root/(label+".log")).open("xb") as log:
            child=subprocess.Popen([sys.executable,"-Bu",str(scripts[worker]),*map(str,arguments)],
                                   cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
            rc=child.wait()
        if rc:
            raise RuntimeError(label+" failed; see local worker log")
    trials=[]
    for size in sorted(SIZES):
        if trials and not admissible(trials[-1],size):
            break
        name="probe-"+str(size)
        start(name,"detector",["probe",v,data,root/name,"--size",size])
        trial=read(root/name/"trained.json")
        result=trial["status"]
        if trial["mode"]!="probe" or result["size"]!=size or not admissible(result,size):
            break
        trials.append(result)
    if not trials:
        raise RuntimeError("no tested high-resolution configuration fits the reserve")
    size=trials[-1]["size"]
    write(root/"selection.json",dict(trials=trials,selected=size,rc4=digest(rc4/"results-44/results.json")))
    start("fit","detector",["fit",v,data,root/"train","--size",size])
    start("replay","evaluation",[v,rc4,root/"train",root/"external"])
    report=read(root/"external/report.json")
    record(root,"review_required",size=size,weight=report["weight"],
           report=digest(root/"external/report.json"),blockers=report["blockers"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("v3",type=Path)
    p.add_argument("rc4",type=Path)
    p.add_argument("--smoke",type=Path,required=True)
    a=p.parse_args()
    root=local_root(Path.cwd())
    if (root/"queue.json").exists():
        raise FileExistsError("run is already registered")
    try:
        run(root,local_root(a.v3),local_root(a.rc4),local_root(a.smoke))
    except BaseException as exc:
        record(root,"failed",error=str(exc)[:500])
        raise
