"""Single-use RC5 to RC8 training and evaluation. Does not switch a production model."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS, checked
from tsr_rc5_chain import active, free
from tsr_rc5_detector import VERSION as PREVIOUS, write
from tsr_rc8_data import verify
from tsr_rc8_face import checked_heads, legacy_split
from tsr_rc8_forward import CONTROL, PANELS, NEGATIVE, backgrounds, replay
from tsr_rc8_gt import VERSION, new_dir
from tsr_rc8_handoff import (PARENT, RC5_QUEUE, SUCCESSOR_QUEUE, handoff, held,
                              matches, release, waiter, unit_value)
from tsr_rc8_sampler import PASSES, STEPS
from tsr_rc8_train import RESERVE, INITIAL, INPUT, PEAK

HERE = Path(__file__).resolve().parent
DATA = "36ff860999e749b4642e745f6d237d4826e5fda57fdfa3cbd2ddd2d1198791a9"
CONTROLS = {"production":"prod1", "rc4":"rc4a", "v3":"v3a"}
PANELS_ALL = ("calibration","native","external","site")
COUNT = {"calibration":475,"native":572,"external":1468,"site":6666}
CODE = ("tsr_country", "tsr_mining", "tsr_training_guard", "tsr_v3_mine", "tsr_v4_faces",
        "tsr_v4_train", "tsr_geometry", "train_tsr_sign_global_multi", "tsr_binary", "tsr_acceptance",
        "tsr_rc3_local", "tsr_rc4_full", "tsr_rc4_fit_full", "tsr_rc4_tiles", "tsr_rc5_detector",
        "tsr_rc5_eval", "tsr_rc5_chain", "tsr_native_replay", "tsr_native_sample", "perception_engine",
        "tsr_rc8", "tsr_rc8_data", "tsr_rc8_features", "tsr_rc8_eval", "tsr_rc8_forward", "tsr_rc8_context",
        "tsr_rc8_preflight", "tsr_rc8_face", "tsr_rc8_stage", "tsr_rc8_review", "tsr_rc8_gt",
        "tsr_rc8_handoff", "tsr_rc8_train", "tsr_rc8_sampler", "tsr_rc8_chain")


def read(f):
    return json.loads(f.read_bytes())


def snapshot():
    files={Path(importlib.util.find_spec(mod).origin).resolve() for mod in CODE}
    if not set(HERE/(name+".py") for name in CODE if name.startswith("tsr_rc8")) <= files:
        raise ValueError("experiment modules shadowed")
    for package in ("ultralytics","torch","transformers"):
        site=Path(importlib.util.find_spec(package).origin).resolve()
        files.add(site)
        if package=="ultralytics":
            files.update(site.parent/p for p in ("engine/trainer.py","data/augment.py","data/dataset.py",
                         "models/yolo/detect/train.py","utils/loss.py","nn/tasks.py","cfg/models/v8/yolov8-p2.yaml"))
    files.update(HERE.glob("*.py"))
    return {str(p):digest(p) for p in sorted(files)}


def parent_gate(root):
    if digest(root/"queue.json")!=RC5_QUEUE:
        raise ValueError("different RC5 execution")
    s=read(root/"status.json")
    if (s.get("version")!=PREVIOUS or s["stage"]!="review_required" or s["size"]!=INPUT
            or not s["validation_only"] or s["approved"]):
        raise ValueError("RC5 did not complete its replay")
    r=json.loads(checked(root,"external/report.json",s["report"]))
    t=read(root/"train/trained.json")
    model=root/"train/fit/weights/best.pt"
    if (r["test"]!=PINS["holdout-all/test.json"] or r["version"]!=PREVIOUS
            or t["mode"]!="fit" or t["version"]!=PREVIOUS or not t["validation_only"]
            or not (digest(model)==s["weight"]==r["weight"]==t["best"])
            or t["pin"]!=digest(root/"train/pin.json") or t["status"]["size"]!=INPUT
            or t["status"]["oom"] or t["status"]["batches"]<=0):
        raise ValueError("unverified RC5 teacher")
    return t["best"]


def verify_fit(folder, mode, parent_sha, steps):
    fit=read(folder/"trained.json")
    p=json.loads(checked(folder,"pin.json",fit["pin"]))
    s=fit["status"]
    if (fit["mode"]!=mode or fit["data"]!=DATA or fit["version"]!=VERSION
            or fit["parent"]!=p["parent"] or fit["parent"]!=parent_sha or fit["approved"]
            or not fit["validation_only"] or p["code"]!=digest(HERE/"tsr_rc8_train.py")
            or p["data_pin"]!=DATA or s["oom"] or s.get("error") or s["completed"]!=s["passes"]
            or s["batches"]!=steps or s["negative_steps"]<1
            or fit["best"]!=digest(folder/"fit/weights/best.pt")
            or fit["last"]!=digest(folder/"fit/weights/last.pt")):
        raise ValueError("missing or invalid fit "+mode)
    if mode!="cpu" and (not 0<s["peak_mib"]<=PEAK or s["min_free_mib"]<RESERVE or s["size"]!=INPUT):
        raise ValueError("GPU safety margin")
    if mode=="fit" and (s["passes"]!=PASSES or s["steps"]!=STEPS or s["negative_steps"]!=2660):
        raise ValueError("missing planned exposure")
    return fit["best"]


def check_controls(base):
    identity={}
    for name,folder in CONTROLS.items():
        d=base/folder
        state=read(d/"ready.json")
        if (state["panels"]!=PANELS or state["mode"]!="baseline" or state["code"]!=name
                or state["device"]!="cpu" or state["version"]!=VERSION
                or (state["weight"],state["side"])!=CONTROL[name]
                or state["approved"] or not state["validation_only"]):
            raise ValueError("unbound control "+name)
        for panel in PANELS_ALL:
            out=state["outputs"][panel]
            if out["count"]!=COUNT[panel] or digest(d/(panel+".jsonl"))!=out["sha"]:
                raise ValueError("missing control "+panel)
        identity[name]=digest(d/"ready.json")
    return identity


def training_inputs(base, smoke, audit):
    verify_fit(smoke,"cpu",CONTROL["early"][0],12)
    info=read(audit/"checked.json")
    if (info["data"]!=DATA or info["source"]!=digest(HERE/"tsr_rc8_preflight.py")
            or info["totals"]["train"]["frames"]!=70922 or info["totals"]["val"]["frames"]!=8260):
        raise ValueError("incomplete input audit")
    if len(backgrounds(base))!=85:
        raise ValueError("wrong development backgrounds")
    return dict(smoke=digest(smoke/"trained.json"),audit=digest(audit/"checked.json"),background=NEGATIVE)


def sidecars(base, smoke, face, face_pin, audit):
    decision=json.loads(checked(face,"frozen.json",face_pin))
    if decision["approved"] or not decision["validation_only"] or decision["data"]!=DATA:
        raise ValueError("verifier task mismatch")
    if "surround" not in checked_heads(face,face_pin):
        raise ValueError("missing wider view")
    return dict(training_inputs(base,smoke,audit),face=face_pin,controls=check_controls(base))


def pending(base, keys):
    todo=[]
    for key in keys:
        marker="complete.json" if key in ("xmlfeat1","chipfeat1") else "ready.json"
        if (base/key/marker).is_file():
            continue
        if not active("tsr8-"+key):
            if (base/key/marker).is_file():
                continue
            raise RuntimeError("required CPU job has no frozen output: "+key)
        todo.append(key)
    return todo


def stage_environment(cuda):
    env=os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"]="0" if cuda else ""
    env["PYTHONPATH"]=str(HERE)+os.pathsep+env.get("PYTHONPATH","")
    return env


def run(base,v,q,z,job,smoke,face,face_pin,audit,check_only):
    data=base/"dataset01"
    state=dict(version=VERSION,created=time.time(),approved=[],validation_only=True,finished=[])
    def status(name,**kw):
        state.update(stage=name,updated=time.time())
        write(job/"status.json",dict(state,**kw))
        if name not in ("waiting_for_teacher","waiting_memory"):
            print(name,time.strftime("%F %T"),flush=True)

    def verify_code():
        if (snapshot()!=origin or digest(job/"queue.json")!=state["queue"]
                or digest(q/"queue.json")!=RC5_QUEUE or digest(z/"queue.json")!=SUCCESSOR_QUEUE):
            raise ValueError("unexpected training or dependency change")

    def task(name,script,args,cuda=True):
        if cuda:
            if not held(job) or active(PARENT) or state["teacher"]!=parent_gate(q):
                raise RuntimeError("concurrent execution or teacher mismatch")
            start=time.monotonic()
            while True:
                try:
                    remaining=free()
                except (ValueError,subprocess.SubprocessError):
                    remaining=0
                if remaining>=INITIAL:
                    break
                if time.monotonic()-start>2700:
                    raise RuntimeError("insufficient free memory for 45 minutes")
                status("waiting_memory",upcoming=name,free_mib=remaining)
                time.sleep(30)
        if shutil.disk_usage(job).free < 100*(1<<30):
            raise RuntimeError("low SSD space")
        verify_code()
        status(name)
        with (job/(name+".log")).open("xb") as file:
            subprocess.run([sys.executable,"-Bu",str(HERE/script),*map(str,args)],cwd=base,
                           env=stage_environment(cuda),stdout=file,stderr=subprocess.STDOUT,check=True)
        state["finished"].append(name)

    try:
        status("preflight")
        if (not os.statvfs("/mnt").f_flag & os.ST_RDONLY or not check_only and
                (os.environ.get("CUDA_VISIBLE_DEVICES")!="0" or any(
                    not os.statvfs(d).f_flag & os.ST_RDONLY for d in
                    (HERE,data/"images",data/"labels/train",data/"labels/val",q,z)))):
            raise RuntimeError("isolation mismatch")
        if any(p.parent!=base for p in (job,smoke,face,audit)) or data!=local_root(data):
            raise ValueError("outside experiment")
        origin=snapshot()
        initial=waiter(q,z)
        build=face_pin=="build"
        if build:
            if face.exists():
                raise ValueError("head already exists")
            old=local_root(Path(initial["cmd"][4]))
            if old!=q.parent/"v4-rc3-20261226" or str(v)!=initial["cmd"][3]:
                raise ValueError("wrong training archive")
            old_train,old_dev,_=legacy_split(base,old)
            if len(old_train)!=4900 or len(old_dev)!=387:
                raise ValueError("incorrect old crop exclusions")
            assets=training_inputs(base,smoke,audit)
            crops=("xmlfeat1","chipfeat1","wide2")
            assets.update(prepare=list(crops),controls=CONTROLS,face=str(face))
            pending(base,(*crops,*CONTROLS.values()))
        else:
            assets=sidecars(base,smoke,face,face_pin,audit)
        state.update(epoch=read(q/"train/progress.json")["epoch"])
        status("checking_local_inputs")
        # Full re-read early enough to avoid leaving the free GPU waiting for input checks.
        verify(data,DATA,content=not check_only)
        queue=dict(version=VERSION,created=state["created"],scripts=origin,assets=assets,waiter=initial,
                   rc5=RC5_QUEUE,rc67=SUCCESSOR_QUEUE,panels=PANELS,training_data=DATA,
                   gpu=dict(peak_mib=PEAK,start_mib=INITIAL,reserve_mib=RESERVE),
                   validation_only=True,approved=[])
        write(job/"queue.json",queue)
        state["queue"]=digest(job/"queue.json")
        verify_code()
        if check_only:
            status("preflight_passed")
            return
        if build:
            def await_cpu(keys):
                while True:
                    tasks=pending(base,keys)
                    if not tasks:
                        return
                    if (not active(PARENT) or time.time()-state["created"]>13*3600
                            or read(q/"status.json")["stage"]=="failed"):
                        raise RuntimeError("unexpected CPU stage delay")
                    state.update(epoch=read(q/"train/progress.json")["epoch"])
                    status("waiting_for_teacher",cpu_pending=tasks)
                    time.sleep(30)
            await_cpu(crops)
            task("verify-head","tsr_rc8_face.py",[old,data,DATA,face,base/crops[0],base/crops[1],
                                                   "--context",base/crops[2]],False)
            face_pin=digest(face/"frozen.json")
            state.update(face_pin=face_pin)
            await_cpu(CONTROLS.values())
            assets=sidecars(base,smoke,face,face_pin,audit)
            write(job/"locked.json",dict(queue=state["queue"],assets=assets,validation_only=True,approved=[]))
            state.update(lock=digest(job/"locked.json"))
        try:
            while True:
                if not active(PARENT):
                    raise RuntimeError("teacher ended before safe handoff")
                step=read(q/"status.json")["stage"]
                prog=read(q/"train/progress.json")
                if step=="failed" or prog.get("oom"):
                    raise RuntimeError("parent training failure")
                if step in ("replay","review_required") or prog.get("epoch",0)>=15:
                    break
                if time.time()-state["created"]>30*3600:
                    raise TimeoutError("RC5 deadline")
                state.update(epoch=prog["epoch"])
                status("waiting_for_teacher")
                time.sleep(20)
            verify_code()
            if assets!=sidecars(base,smoke,face,face_pin,audit):
                raise ValueError("asset drift")
            if not matches(initial,waiter(q,z)):
                raise RuntimeError("different pending downstream worker")
            handoff(job,q,z,initial)
            status("awaiting_parent_exit")
            before=time.monotonic()
            while active(PARENT):
                if time.monotonic()-before>6*3600 or not held(job):
                    raise TimeoutError("unexpected parent activity")
                time.sleep(10)
            state["teacher"]=parent_gate(q)
            if unit_value(PARENT,"ActiveState")!="inactive":
                raise RuntimeError("unclean RC5 exit")
            status("verifying_transfer")
            parent=q/"train/fit/weights/best.pt"
            for mode in ("probe","fit"):
                task(mode,"tsr_rc8_train.py",[mode,data,DATA,parent,state["teacher"],job/mode])
                best=verify_fit(job/mode,mode,state["teacher"],12 if mode=="probe" else PASSES*STEPS)
            plan=read(audit/"checked.json")["planned"]
            if read(job/"fit/trained.json")["status"]["boxes_seen"]!=sum(c["boxes"] for c in plan.values()):
                raise ValueError("missing ground truth exposure")
            write(job/"checkpoints.json",dict(rc5=state["teacher"],rc8=best))
            state.update(best=best,checkpoints=digest(job/"checkpoints.json"))
            for name,weight in (("rc8",job/"fit/fit/weights/best.pt"),("rc5",parent)):
                if digest(job/"checkpoints.json")!=state["checkpoints"]:
                    raise ValueError("weight binding changed")
                task(name+"-raw","tsr_rc8_chain.py",["replay",v,job,name,weight,state["checkpoints"]])
                task(name+"-features","tsr_rc8_eval.py",["features",v,face,face_pin,job/(name+"-features"),
                                                         "--detector",job/(name+"-raw")])
        finally:
            release(job)
        if check_controls(base)!=assets["controls"]:
            raise ValueError("baseline changed")
        for name in ("rc8","rc5"):
            task(name+"-calibration","tsr_rc8_eval.py",["calibrate",v,face,face_pin,job/(name+"-calibration"),
                    "--detector",job/(name+"-raw"),"--features",job/(name+"-features")],False)
        task("compare","tsr_rc8_eval.py",["compare",v,face,face_pin,job/"comparison","--run",job],False)
        result=job/"comparison/report.json"
        report=read(result)
        if (report["approved"] or not report["validation_only"] or report["version"]!=VERSION
                or report["registry"]["rc8"]["weight"]!=best or report["registry"]["rc5"]["weight"]!=state["teacher"]):
            raise ValueError("evaluation identity")
        status("review_required",report=digest(result),blockers=report["blockers"])
    except BaseException as exc:
        status("failed",error=str(exc)[:600],failed_stage=state.get("stage"))
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(required=True,dest="mode")
    command=sub.add_parser("run")
    for key in ("v","q","z","job","smoke","face","audit"):
        command.add_argument(key,type=Path)
    command.add_argument("face_pin")
    command.add_argument("--check-only",action="store_true")
    worker=sub.add_parser("replay")
    worker.add_argument("v",type=Path)
    worker.add_argument("job",type=Path)
    worker.add_argument("code",choices=("rc5","rc8"))
    worker.add_argument("weight",type=Path)
    worker.add_argument("binding")
    a=parser.parse_args()
    base=local_root(Path.cwd())
    if a.mode=="run":
        face=(local_root(a.face.parent)/a.face.name if a.face_pin=="build" else local_root(a.face))
        run(base,local_root(a.v),local_root(a.q),local_root(a.z),new_dir(a.job),local_root(a.smoke),
            face,a.face_pin,local_root(a.audit),a.check_only)
    else:
        job=local_root(a.job)
        if not held(job) or active(PARENT):
            raise ValueError("cannot use GPU now")
        paths=json.loads(checked(job,"checkpoints.json",a.binding))
        replay(base,local_root(a.v),a.code,a.weight.resolve(),paths[a.code],INPUT,new_dir(job/(a.code+"-raw")),
               "tiles",PANELS_ALL+("background",),True)
