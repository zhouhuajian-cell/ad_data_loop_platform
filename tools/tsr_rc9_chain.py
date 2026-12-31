"""One-shot single-foreground comparison, behind the existing RC5/8/6/7 jobs."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_rc5_chain import active, free
from tsr_rc5_detector import write
from tsr_rc8_chain import (DATA, CONTROLS, PANELS_ALL, parent_gate, check_controls,
                           read, PARENT, SUCCESSOR_QUEUE)
from tsr_rc8_handoff import SUCCESSOR
from tsr_rc8_data import verify
from tsr_rc8_forward import replay, CONTROL
from tsr_rc8_gt import new_dir
from tsr_rc8_train import INPUT, INITIAL, RESERVE, PEAK, train
from tsr_rc9_detector import VERSION, NAME, ACTIVE

HERE=Path(__file__).resolve().parent
HOME=HERE.parent
ROOT=HOME.parent
BASE=ROOT/"tsr-recovery-rc8-20261227"
OLD=BASE/"chain01"
Q=ROOT/"v4-rc5-20261227"
Z=ROOT/"rc6-rc7-20261227"
V=ROOT/"v3-ro-20261226"
JOB=HOME/"trial1"
FACE="8a04edc77a1ae6cce15d27e5704c5ff9aea903382ab6b49e1c19b9bb96518899"
QUEUE="1240952fb308c38766941c079f3c3196558a1a4109be209a4d314da8775533da"
LOCK="6d4559e70e4c1f9257c04b8b70e1abb1d59efca7a98773fc0121af2edc93e760"
UNITS=(PARENT,"tsr8-chain01",SUCCESSOR)


def require(flag, message):
    if not flag:
        raise ValueError(message)


def pins():
    for path in (HERE,HOME,BASE,OLD,V,Q,Z,JOB):
        require(local_root(path)==path,"local roots only")
    require(all(os.statvfs(path).f_flag & os.ST_RDONLY for path in ("/mnt",BASE,Q,Z,V,HERE)),
            "missing read-only isolation")
    original=json.loads(checked(OLD,"queue.json",QUEUE))
    lock=json.loads(checked(OLD,"locked.json",LOCK))
    require(lock["queue"]==QUEUE and lock["assets"]["face"]==FACE and
            digest(Z/"queue.json")==SUCCESSOR_QUEUE,"queue drift")
    for path,sha in original["scripts"].items():
        require(digest(Path(path))==sha,"base module drift: "+path)
    for name in ("tsr_rc8","tsr_rc8_eval","tsr_rc8_train","tsr_rc8_forward","tsr_rc9_detector"):
        require(Path(__import__(name).__file__).resolve()==HERE/(name+".py"),"wrong package "+name)
    return {p.name:digest(p) for p in sorted(HERE.glob("*.py"))}


def completed(folder,mode,parent):
    m=read(folder/"trained.json")
    pin=json.loads(checked(folder,"pin.json",m["pin"]))
    s=m["status"]
    require(m["version"]==VERSION and m["mode"]==mode and not m["approved"] and m["validation_only"]
            and pin["parent"]==m["parent"]==parent and m["data"]==pin["data_pin"]==DATA
            and pin["transfer"]==digest(HERE/"tsr_rc9_detector.py")
            and pin["code"]==digest(HERE/"tsr_rc8_train.py")
            and pin["classes"]==[NAME] and pin["params"]["single_cls"]
            and not s["oom"] and s["completed"]==s["passes"] and s["negative_steps"]>0
            and s["batches"]==(98304 if mode=="fit" else 12)
            and m["best"]==digest(folder/"fit/weights/best.pt")
            and m["last"]==digest(folder/"fit/weights/last.pt"),"invalid "+mode)
    if mode!="cpu":
        require(s["size"]==INPUT and s["min_free_mib"]>=RESERVE and 0<s["peak_mib"]<=PEAK,"GPU reserve")
    if mode=="fit":
        require(s["boxes_seen"]==355247 and s["negative_steps"]==2660,"exposure mismatch")
    return m["best"]


def prepare():
    scripts=pins()
    pilot=completed(HOME/"cpu2","cpu",CONTROL["early"][0])
    proof=read(HOME/"parity.json")
    flow=read(HOME/"workflow2.json")
    require(proof["code"]==scripts["tsr_rc9_detector.py"] and proof["teacher"]==CONTROL["early"][0]
            and len(proof["rows"])==3 and all(n==51000 and b<.001 and s<1e-5 for _,n,b,s,_ in proof["rows"])
            and flow["pilot"]==pilot and [r[0] for r in flow["rows"]]==[r[0] for r in proof["rows"]]
            and sum(r[2] for r in flow["rows"])>0,"missing CPU proof")
    audit=json.loads(checked(BASE/"audit1","checked.json",read(OLD/"locked.json")["assets"]["audit"]))
    for split in ("train","val"):
        c=audit["totals"][split]
        require(sum(c["class_"+str(k)] for k in ACTIVE)==c["boxes"],"invalid foreground taxonomy")
    rows,plan,stamp=verify(BASE/"dataset01",DATA)
    require(len(rows)==79182 and sum(map(len,plan))==98304 and
            not any(r["country"]=="RO" for r in rows),"wrong population")
    return dict(version=VERSION,scripts=scripts,pilot=pilot,parity=digest(HOME/"parity.json"),
                workflow=digest(HOME/"workflow2.json"),data=DATA,plan=stamp["plan"],face=FACE,
                reference=QUEUE,lock=LOCK,wait_for=UNITS,approved=[],validation_only=True)


def reference():
    s=read(OLD/"status.json")
    require(s["stage"]=="review_required" and s["queue"]==QUEUE and s["lock"]==LOCK
            and s["validation_only"] and not s["approved"],"incomplete RC8 comparison")
    r=json.loads(checked(OLD/"comparison","report.json",s["report"]))
    teacher=parent_gate(Q)
    require(r["registry"]["rc5"]["weight"]==teacher and r["registry"]["rc8"]["weight"]==s["best"]
            and r["face"]==FACE and r["validation_only"] and not r["approved"],"wrong parent")
    return r,teacher


def worker(mode):
    from tsr_rc8_eval import descriptors,calibrate,compare
    spec=read(JOB/"queue.json")
    require(pins()==spec["scripts"] and digest(JOB/"queue.json")==sys.argv[2],"unbound job")
    prior,teacher=reference()
    require(not any(active(u) for u in UNITS),"predecessor is active")
    raw=JOB/"rc9-raw"
    feat=JOB/"rc9-features"
    policy=JOB/"rc9-calibration"
    if mode in ("probe","fit"):
        if mode=="fit":
            completed(JOB/"probe","probe",teacher)
        train(BASE/"dataset01",DATA,Q/"train/fit/weights/best.pt",teacher,new_dir(JOB/mode),
              mode,single_front=True)
        return
    best=completed(JOB/"fit","fit",teacher)
    if mode=="raw":
        replay(BASE,V,"rc9",JOB/"fit/fit/weights/best.pt",best,INPUT,new_dir(raw),
               "tiles",PANELS_ALL+("background",),True)
    elif mode=="features":
        descriptors(BASE,V,raw,BASE/"face1",FACE,new_dir(feat),False)
    elif mode=="calibrate":
        calibrate(BASE,raw,feat,FACE,new_dir(policy))
    elif mode=="compare":
        require(check_controls(BASE)==read(OLD/"locked.json")["assets"]["controls"],"changed controls")
        paths={"rc5":OLD,"rc8":OLD,"rc9":JOB}
        compare(BASE,["native","external","site"],
                {k:(BASE/d,CONTROL[k][0]) for k,d in CONTROLS.items()},
                {k:(p/(k+"-raw"),best if k=="rc9" else prior["registry"][k]["weight"]) for k,p in paths.items()},
                {k:p/(k+"-features") for k,p in paths.items()},
                {k:p/(k+"-calibration") for k,p in paths.items()},FACE,new_dir(JOB/"comparison"),prior)
    else:
        raise ValueError(mode)


def run():
    with (JOB/"queue.json").open("x") as f:
        json.dump(prepare(),f,sort_keys=True)
    queue=digest(JOB/"queue.json")
    status=dict(version=VERSION,queue=queue,finished=[],validation_only=True,approved=[])
    def update(stage,**kw):
        status.update(stage=stage,updated=time.time(),**kw)
        write(JOB/"status.json",status)
    try:
        while True:
            busy=[u for u in UNITS if active(u)]
            if not busy:
                break
            update("waiting_predecessors",busy=busy)
            time.sleep(60)
        _,teacher=reference()
        update("verify_inputs",busy=[],parent=teacher)
        verify(BASE/"dataset01",DATA,content=True)
        for stage in ("probe","fit","raw","features","calibrate","compare"):
            gpu=stage not in ("calibrate","compare")
            if gpu:
                while True:
                    try:
                        available=free()
                    except (ValueError,subprocess.SubprocessError):
                        available=0
                    if available>=INITIAL:
                        break
                    update("waiting_memory",upcoming=stage,free_mib=available)
                    time.sleep(60)
            require(shutil.disk_usage(HOME).free>=100*(1<<30),"low SSD space")
            update(stage)
            with (JOB/(stage+".log")).open("xb") as log:
                subprocess.run([sys.executable,"-Bu",str(Path(__file__).resolve()),stage,queue],
                               env=dict(os.environ,CUDA_VISIBLE_DEVICES="0" if gpu else ""),
                               cwd=HOME,stdout=log,stderr=subprocess.STDOUT,check=True)
            status["finished"].append(stage)
        report=JOB/"comparison/report.json"
        r=read(report)
        require(r["version"]==VERSION and r["registry"]["rc9"]["weight"]==completed(JOB/"fit","fit",teacher)
                and r["validation_only"] and not r["approved"],"unverified result")
        update("review_required",report=digest(report),blockers=r["blockers"])
    except Exception as exc:
        update("failed",error=str(exc)[:480],failed_stage=status.get("stage"))
        raise


if __name__=="__main__":
    if sys.argv[1]=="check":
        print(prepare())
    elif sys.argv[1]=="run":
        run()
    else:
        worker(sys.argv[1])
