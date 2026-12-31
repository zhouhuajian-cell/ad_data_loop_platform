"""One-off RC7 checkpoint handoff. Run the RC9 detector before the RC8 comparison."""
from pathlib import Path
import os
import sys
import subprocess
import signal
import json
import time
import tempfile
import shutil
from tsr_country import digest
from tsr_rc5_detector import write
from tsr_rc5_chain import active,free

SRC=Path(__file__).resolve().parent
OUT=SRC.parent
ROOT=OUT.parent
Z=ROOT/"rc6-rc7-20261227"
X=ROOT/"tsr-recovery-rc8-20261227"/"chain01"
Y=ROOT/"tsr-single-rc9-20261227"/"trial1"
W=Z/"student/fit/weights"
A,B,C="tsr67-chain1","tsr8-chain01","tsr9-chain1"
P="tsr9-priority1"
Q9="209c5bab2e4eadbbb56197678e04b08a50669476256167ee2ee15406f681973f"
Q7="e437a10c037e9a8e096e7277f033aff73e996623ab9a1f1018d863daba73d559"


def read(path):
    return json.loads(path.read_bytes())


def ensure(ok,message):
    if not ok:
        raise RuntimeError(message)


def identity(unit,paused=False):
    spec=read(SRC/"session.json")
    item=spec[unit]
    pid=item["MainPID"]
    d=Path("/proc")/pid
    fields=(d/"stat").read_text().rsplit(")",1)[1].split()
    live=subprocess.check_output(["systemctl","show",unit,"-p","MainPID","--value"],text=True).strip()
    ensure(live==pid and fields[19]==item["start"] and (d/"cmdline").read_text().split("\0")[:-1]==item["args"]
           and Path("/proc/sys/kernel/random/boot_id").read_text()==spec["boot"],"unit changed "+unit)
    if unit in (B,C):
        ensure(len(list((d/"task").iterdir()))==1 and not (d/"task"/pid/"children").read_text().strip()
               and (not paused or fields[0]=="T"),"waiter not idle")
    return int(pid)


def release():
    marker=OUT/"held"
    if marker.exists():
        os.kill(identity(B),signal.SIGCONT)
        marker.unlink()


def check7():
    import tsr_rc67_chain as kd
    spec=read(SRC/"session.json")
    ensure(digest(Z/"queue.json")==Q7 and kd.environment(Z)==read(Z/"queue.json")["code"],"RC7 drift")
    ensure(digest(Z/"student/pin.json")==spec["pin"] and digest(Z/"rc6/report.json")==spec["rc6"]
           and digest(Z/"kd-probe/trained.json")==spec["probe"],"RC7 evidence drift")
    ensure(kd.ready(ROOT/"v4-rc5-20261227")==read(Z/"student/pin.json")["teacher"],"teacher drift")


def launch7(check=False):
    spec=read(SRC/"session.json")[A]
    args=["systemd-run","--property=ReadOnlyPaths=/mnt "+str(SRC),"--working-directory="+str(Z),
          "--property=Nice=12"]+["--setenv="+s for s in spec["Environment"].split()]
    if check:
        args+=["--wait","--pipe","--setenv=CUDA_VISIBLE_DEVICES="]
    else:
        args+=["--unit=tsr7-last1"]
    subprocess.run(args+[sys.executable,"-Bu",str(Path(__file__).resolve()),"check7" if check else "resume7"],check=True)


def resume7():
    checkpoint=read(OUT/"checkpoint.json")
    ensure(not active(A) and digest(W/"last.pt")==checkpoint["last"],"RC7 still running or checkpoint changed")
    write(Z/"status.json",dict(checkpoint["state"],stage="paused_after_epoch1",
                                updated=time.time(),checkpoint=checkpoint["last"],waiting_for=[P,B]))
    while active(P) or active(B):
        time.sleep(30)
    ensure(not active(A) and not active(C) and checkpoint["script"]==digest(SRC/"tsr_rc67_chain.py"),
           "conflicting RC7 resume")
    check7()
    import tsr_rc67_chain as kd
    kd.run(Z,ROOT/"v3-ro-20261226",ROOT/"v4-rc3-20261226",ROOT/"v4-rc5-20261227","tsr45-chain1",checkpoint)


def checkpoint():
    spec=read(SRC/"session.json")
    state=read(Z/"status.json")
    ensure(state["stage"]=="distill" and state["finished"]==["rc6-replay","kd-probe"]
           and digest(Z/"queue.json")==Q7 and digest(Z/"student/pin.json")==spec["pin"],"wrong RC7 stage")
    last=digest(W/"last.pt")
    ensure(last==digest(W/"epoch0.pt")==digest(W/"best.pt"),"incomplete RC7 epoch")
    import torch
    torch.set_num_threads(1)
    ck=torch.load(W/"last.pt",map_location="cpu",weights_only=False)
    ensure(ck["epoch"]==0 and ck["optimizer"] and ck["ema"] is not None and ck["train_args"]["epochs"]==6,
           "non-resumable checkpoint")
    return dict(queue=Q7,state=state,last=last,epoch=1,script=digest(SRC/"tsr_rc67_chain.py"),
                **{k:spec[k] for k in ("pin","rc6","probe")})


def early(mode):
    import tsr_rc9_chain as rc
    from tsr_rc8_eval import descriptors,calibrate
    ensure(digest(Y/"queue.json")==Q9 and rc.pins()==read(Y/"queue.json")["scripts"],"RC9 drift")
    identity(B,True)
    ensure(not active(A) and not active(C) and not active(rc.PARENT),"concurrent task")
    teacher=rc.parent_gate(rc.Q)
    tempfile.tempdir=str(OUT/"ipc")
    if mode in ("probe","fit"):
        if mode=="fit":
            rc.completed(Y/"probe","probe",teacher)
        rc.train(rc.BASE/"dataset01",rc.DATA,rc.Q/"train/fit/weights/best.pt",teacher,
                 rc.new_dir(Y/mode),mode,single_front=True)
        rc.completed(Y/mode,mode,teacher)
        return
    best=rc.completed(Y/"fit","fit",teacher)
    raw,feat=Y/"rc9-raw",Y/"rc9-features"
    if mode=="raw":
        rc.replay(rc.BASE,rc.V,"rc9",Y/"fit/fit/weights/best.pt",best,rc.INPUT,rc.new_dir(raw),
                  "tiles",rc.PANELS_ALL+("background",),True)
    elif mode=="features":
        descriptors(rc.BASE,rc.V,raw,rc.BASE/"face1",rc.FACE,rc.new_dir(feat),False)
    else:
        ensure(mode=="calibrate","invalid stage")
        calibrate(rc.BASE,raw,feat,rc.FACE,rc.new_dir(Y/"rc9-calibration"))


def execute(mode,cuda):
    if cuda:
        while free()<9300:
            time.sleep(30)
    ensure(shutil.disk_usage(OUT).free>100*(1<<30),"low disk space")
    args=[str(Path(__file__).resolve()),mode] if mode!="compare" else [str(Y.parent/"src/tsr_rc9_chain.py"),mode,Q9]
    log=Y/(mode+".log")
    with log.open("xb") as f:
        child=subprocess.Popen([sys.executable,"-Bu",*args],env=dict(os.environ,CUDA_VISIBLE_DEVICES="0" if cuda else ""),
                               stdout=f,stderr=subprocess.STDOUT)
        start=time.monotonic()
        while child.poll() is None:
            if mode in ("probe","fit"):
                progress=Y/mode/"progress.json"
                idle=time.time()-progress.stat().st_mtime if progress.exists() else time.monotonic()-start
                if idle>1800:
                    child.terminate()
                    child.wait(timeout=45)
                    raise TimeoutError("RC9 stalled")
            time.sleep(5)
        ensure(child.returncode==0,"failed "+mode)


def main(check):
    import tsr_rc9_chain as rc
    ensure(digest(Y/"queue.json")==Q9 and rc.pins()==read(Y/"queue.json")["scripts"],"invalid RC9 queue")
    ensure(read(X/"status.json")["stage"]=="waiting_gpu" and read(Y/"status.json")["stage"]=="waiting_predecessors"
           and read(Z/"status.json")["stage"]=="distill","unexpected stage")
    for u in (A,B,C):
        identity(u)
    rc.prepare()
    launch7(True)
    if check:
        return
    status=read(Y/"status.json")
    def update(stage,**extra):
        status.update(stage=stage,updated=time.time(),busy=[],**extra)
        write(Y/"status.json",status)
        write(OUT/"progress.json",status)
    plan=dict(order=["rc9","rc8","compare","rc7"],queue=Q9,code=digest(Path(__file__)),
              stage="checking_inputs",approved=[],validation_only=True)
    write(OUT/"order.json",plan)
    rc.verify(rc.BASE/"dataset01",rc.DATA,content=True)
    plan.update(stage="waiting_epoch1",updated=time.time())
    write(OUT/"order.json",plan)
    while not (W/"epoch0.pt").exists():
        identity(A)
        ensure(read(Z/"status.json")["stage"]=="distill","unexpected RC7 change")
        progress=read(Z/"student/progress.json")
        write(OUT/"progress.json",dict(stage="waiting_epoch1",updated=time.time(),rc7=progress))
        time.sleep(5)
    time.sleep(3)
    snap=checkpoint()
    write(OUT/"checkpoint.json",snap)
    identity(C)
    ensure(read(Y/"status.json")["stage"]=="waiting_predecessors","RC9 already started")
    subprocess.run(["systemctl","stop",C],check=True)
    try:
        ensure(read(X/"status.json")["stage"]=="waiting_gpu","RC8 already running")
        waiter=identity(B)
        (OUT/"held").touch(exist_ok=False)
        os.kill(waiter,signal.SIGSTOP)
        time.sleep(.25)
        identity(B,True)
        identity(A)
        ensure(digest(W/"last.pt")==snap["last"] and read(Z/"student/progress.json")["epoch"]<=2,"checkpoint advanced")
        subprocess.run(["systemctl","stop",A],check=True)
        ensure(digest(W/"last.pt")==snap["last"],"checkpoint changed at handoff")
        launch7()
        write(OUT/"paused.json",dict(epoch=1,at=time.time(),last=snap["last"]))
        update("starting",parent=rc.parent_gate(rc.Q),priority=digest(OUT/"order.json"))
        for mode in ("probe","fit","raw","features","calibrate"):
            update(mode)
            execute(mode,mode!="calibrate")
            status["finished"].append(mode)
    except Exception as e:
        update("failed",error=str(e),failed_stage=status["stage"])
        raise
    finally:
        release()
    update("waiting_rc8_comparison")
    while active(B):
        time.sleep(30)
    try:
        update("compare")
        execute("compare",False)
        path=Y/"comparison/report.json"
        result=read(path)
        ensure(result["version"]==rc.VERSION and result["validation_only"] and not result["approved"]
               and result["registry"]["rc9"]["weight"]==rc.completed(Y/"fit","fit",status["parent"]),"report mismatch")
        status["finished"].append("compare")
        update("review_required",report=digest(path),blockers=result["blockers"])
    except Exception as e:
        update("failed",error=str(e),failed_stage=status["stage"])
        raise


if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="release":
        release()
    elif mode=="resume7":
        resume7()
    elif mode=="check7":
        check7()
    elif mode in ("probe","fit","raw","features","calibrate"):
        early(mode)
    elif mode in ("run","check"):
        main(mode=="check")
    else:
        raise ValueError(mode)
