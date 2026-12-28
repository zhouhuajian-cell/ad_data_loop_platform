"""Restart the pre-batch RC8 loader failure with short local multiprocessing paths."""
import os
from pathlib import Path
import sys
import tempfile
import time
import subprocess
import shutil
import json

import tsr_rc8_chain as chain
from tsr_rc8_handoff import SUCCESSOR
from tsr_rc8_train import train
from tsr_rc8_gt import new_dir
from tsr_rc5_detector import write
from tsr_country import digest

base=Path.cwd()
job=base/"chain01"
fix=base/"restore01"
q=base.parent/"v4-rc5-20261227"
z=base.parent/"rc6-rc7-20261227"
v=base.parent/"v3-ro-20261226"
data=base/"dataset01"
src=Path(__file__).resolve()
read=chain.read
queue="1240952fb308c38766941c079f3c3196558a1a4109be209a4d314da8775533da"
lock="6d4559e70e4c1f9257c04b8b70e1abb1d59efca7a98773fc0121af2edc93e760"


def verify():
    if not all(os.statvfs(p).f_flag & os.ST_RDONLY for p in
               ("/mnt",q,z,data/"images",data/"labels/train",data/"labels/val",src,chain.HERE)):
        raise ValueError("missing isolation")
    if (digest(job/"queue.json")!=queue or digest(job/"locked.json")!=lock
            or chain.snapshot()!=read(job/"queue.json")["scripts"]
            or digest(z/"queue.json")!=chain.SUCCESSOR_QUEUE):
        raise ValueError("queue or code drift")
    s=read(job/"status.json")
    if s["teacher"]!=chain.parent_gate(q) or chain.active(chain.PARENT):
        raise ValueError("teacher mismatch")
    chain.verify_fit(job/"probe","probe",s["teacher"],12)
    return s


def small_tmp():
    path=fix/"ipc"
    if path.resolve()!=path or len(os.fsencode(path/"pymp-abcdefgh"/"listener-abcdefgh"))>=108:
        raise ValueError("unsafe IPC directory")
    path.mkdir(mode=0o700,exist_ok=True)
    tempfile.tempdir=str(path)
    import multiprocessing.connection as ipc
    with ipc.Listener(family="AF_UNIX") as listener:
        print("IPC ok",listener.address,flush=True)


def run():
    s=verify()
    if (s["stage"]!="fit" or s["finished"]!=["verify-head","probe"] or
            (job/"fit/progress.json").exists() or any((job/"fit/fit/weights").iterdir()) or
            b"AF_UNIX path too long" not in (job/"fit.log").read_bytes()):
        raise ValueError("not the known zero-batch failure")
    small_tmp()
    assets=read(job/"locked.json")["assets"]
    face=base/"face1"
    if assets!=chain.sidecars(base,base/"smoke2",face,s["face_pin"],base/"audit1"):
        raise ValueError("changed controls")
    if sys.argv[1]=="check":
        print("preflight passed")
        return
    if not (job/"released.json").exists():
        raise ValueError("waiter release missing")
    write(fix/"before.json",s)
    s.update(recovery=digest(src),fit_folder="fit2")
    def status(stage,**kw):
        s.update(stage=stage,updated=time.time())
        write(job/"status.json",dict(s,**kw))
    def task(name,script,args,gpu=True):
        verify()
        if digest(src)!=s["recovery"] or shutil.disk_usage(base).free<100*(1<<30):
            raise ValueError("script or storage")
        if gpu:
            while chain.active(SUCCESSOR) or chain.free()<chain.INITIAL:
                status("waiting_gpu",next=name)
                time.sleep(30)
        status(name)
        with (job/(name+".log")).open("xb") as f:
            child=subprocess.Popen([sys.executable,"-Bu",str(script),*map(str,args)],
                env=chain.stage_environment(gpu),stdout=f,stderr=subprocess.STDOUT)
            t=time.monotonic()
            while child.poll() is None:
                if name=="fit2" and not (job/"fit2/progress.json").exists() and (
                        time.monotonic()-t>1200 or b"AF_UNIX path too long" in (job/"fit2.log").read_bytes()[-50000:]):
                    child.terminate()
                    child.wait(timeout=30)
                    raise RuntimeError("training did not start")
                time.sleep(5)
            if child.returncode:
                raise RuntimeError(name+" failed")
        s["finished"].append(name)
    try:
        task("fit2",src,["fit"])
        best=chain.verify_fit(job/"fit2","fit",s["teacher"],chain.PASSES*chain.STEPS)
        if read(job/"fit2/trained.json")["status"]["boxes_seen"]!=355247:
            raise ValueError("incomplete exposure")
        write(job/"checkpoints.json",dict(rc5=s["teacher"],rc8=best))
        s.update(best=best,checkpoints=digest(job/"checkpoints.json"))
        evaluator=chain.HERE/"tsr_rc8_eval.py"
        for name in ("rc8","rc5"):
            task(name+"-raw",src,["raw",name])
            task(name+"-features",evaluator,["features",v,face,s["face_pin"],job/(name+"-features"),
                                             "--detector",job/(name+"-raw")])
        if chain.check_controls(base)!=assets["controls"]:
            raise ValueError("controls changed")
        for name in ("rc8","rc5"):
            task(name+"-calibration",evaluator,["calibrate",v,face,s["face_pin"],job/(name+"-calibration"),
                "--detector",job/(name+"-raw"),"--features",job/(name+"-features")],False)
        task("compare",evaluator,["compare",v,face,s["face_pin"],job/"comparison","--run",job],False)
        path=job/"comparison/report.json"
        r=read(path)
        if (r["approved"] or not r["validation_only"] or r["version"]!=chain.VERSION
                or r["registry"]["rc8"]["weight"]!=best or r["registry"]["rc5"]["weight"]!=s["teacher"]):
            raise ValueError("comparison identity")
        status("review_required",report=digest(path),blockers=r["blockers"])
    except Exception as exc:
        status("failed",error=str(exc),failed_stage=s["stage"])
        raise


if __name__=="__main__":
    mode=sys.argv[1]
    if mode in ("check","run"):
        run()
    elif mode in ("fit","raw"):
        s=verify()
        if chain.active(SUCCESSOR) or s["recovery"]!=digest(src):
            raise ValueError("worker conflict")
        parent=q/"train/fit/weights/best.pt"
        if mode=="fit":
            small_tmp()
            train(data,chain.DATA,parent,s["teacher"],new_dir(job/"fit2"),"fit")
        else:
            code=sys.argv[2]
            if digest(job/"checkpoints.json")!=s["checkpoints"]:
                raise ValueError("checkpoint drift")
            weight=parent if code=="rc5" else job/"fit2/fit/weights/best.pt"
            chain.replay(base,v,code,weight,read(job/"checkpoints.json")[code],chain.INPUT,
                         new_dir(job/(code+"-raw")),"tiles",chain.PANELS_ALL+("background",),True)
