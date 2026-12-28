"""Single-use, serial, local RC10 queue. Never changes the serving registry."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from tsr_rc10_scope import local,HOME,B,V,VERSION,require,digest,encode,new_dir,checked
from tsr_rc10_detector import Arm,MEDIUM,LARGE
from tsr_rc10_data import verify10,SELECTION
from tsr_rc10_compare import compare,P
from tsr_rc8_eval import descriptors,calibrate
from tsr_rc8_forward import replay
from tsr_rc8_face import checked_heads
from tsr_rc8_train import checks
from tsr_rc3_local import local_root

DATA="22e8afda2f280d8d5848b9912ea0759bc73d186c771735c875f37a6d0ebc96a3"
FACE="bce91f1a8e6a8fe34bf6c59b52e3dc0fbebca4714c6084ee6adde76937362b81"
SRC=HOME/"src"
WAIT=("tsr8-chain01","tsr9-priority1","tsr7-last1","tsr67-chain1","tsr9-chain1")
ARMS=("rc10m","rc10l")
PANELS=("calibration","background","site","native","external")
read=lambda f:json.loads(f.read_bytes())


def scripts():
    from importlib.util import find_spec
    from tsr_rc8_chain import CODE
    files=set(SRC.glob("*.py"))
    files.update(Path(find_spec(m).origin) for m in (*CODE,"tsr_rc9_detector","torch","ultralytics","transformers"))
    files.update(Path(f) for f in read(B/"chain01/queue.json")["scripts"])
    return {str(p):digest(p) for p in files}


def verify_fit(folder,arm,stage):
    info=read(folder/"trained.json")
    signature=json.loads(checked(folder,"pin.json",info["pin"]))
    status=info["status"]
    require(info["version"]==arm.version and info["mode"]==stage and info["data"]==DATA
            and info["parent"]==(LARGE if arm.large else MEDIUM)
            and signature["experiment"]==arm.code and signature["code"]==digest(SRC/"tsr_rc8_train.py")
            and status["completed"]==status["passes"] and not status["oom"] and not status.get("error")
            and status["batches"]==(98304 if stage=="fit" else 12) and status["negative_steps"]>0
            and info["validation_only"] and not info["approved"]
            and digest(folder/"fit/weights/best.pt")==info["best"],"fit contract")
    if stage!="cpu":
        require(status["size"]==arm.size and status["peak_mib"]>0,"missing GPU probe")
        checks(status["min_free_mib"],status["peak_mib"],0)
    return info["best"]


def stage(folder,key,action):
    arm=Arm(key)
    pin=verify_fit(folder/"fit",arm,"fit")
    dest=new_dir(folder/action)
    if action=="raw":
        replay(B,V,key,folder/"fit/fit/weights/best.pt",pin,1536,dest,"tiles",PANELS,True)
    elif action=="features":
        descriptors(B,V,folder/"raw",HOME/"heads1",FACE,dest,False)
    elif action=="policy":
        calibrate(B,folder/"raw",folder/"features",FACE,dest)
    elif action=="comparison":
        compare(key,folder,pin,FACE,dest)
    else:
        raise ValueError(action)


def waiting():
    active=[]
    for unit in WAIT:
        state=subprocess.check_output(["systemctl","show",unit,"-p","ActiveState","--value"],text=True).strip()
        if state not in ("inactive","failed"):
            active.append(unit)
    if not active:
        free=subprocess.check_output(["nvidia-smi","--query-gpu=memory.free","--format=csv,noheader,nounits"],
                                     timeout=10,text=True).strip()
        if int(free)<9600:
            active.append("gpu_headroom")
    return active


def preflight():
    local()
    for lock in ("/data/render_hybrid/.objtask.lock","/data/avsynth/state/clip_flow/.mining.lock"):
        f=Path(lock)
        require(f.resolve(strict=True)==f and local_root(f.parent)==f.parent,"non-local GPU lease")
    checked(HOME/"data1","ready.json",DATA)
    checked(SRC,"selected.json",SELECTION)
    checked_heads(HOME/"heads1",FACE)
    require(not os.statvfs(HOME).f_flag & os.ST_RDONLY and
            all(os.statvfs(d).f_flag & os.ST_RDONLY for d in (SRC,HOME.parent/"tsr-single-rc9-20261227")),"isolate controls")
    for k in ARMS:
        verify_fit(HOME/("cpu"+k[-1]+"1"),Arm(k),"cpu")


def queue(root):
    state=dict(version=VERSION,data=DATA,face=FACE,scripts=scripts(),approved=[],validation_only=True,reports={})
    def mark(name,**kw):
        state.update(stage=name,updated=time.time(),**kw)
        tmp=root/"state.tmp"
        tmp.write_bytes(encode(state))
        tmp.replace(root/"status.json")
    try:
        mark("preflight")
        preflight()
        mark("checking_content")
        verify10(HOME/"data1",DATA,content=True)
        for k in ARMS:
            folder=new_dir(root/k)
            for action in ("probe","fit","raw","features","policy","comparison"):
                name=k+"-"+action
                gpu=action in ("probe","fit","raw","features")
                if gpu:
                    busy=waiting()
                    while busy:
                        mark("waiting_"+name,busy=busy)
                        time.sleep(60)
                        busy=waiting()
                require(scripts()==state["scripts"],"source drift")
                require(read(P/"progress.json")["stage"]=="review_required","RC9 control not ready")
                mark(name,busy=[])
                if action in ("probe","fit"):
                    if action=="fit":
                        verify_fit(folder/"probe",Arm(k),"probe")
                    cmd=[SRC/"tsr_rc10_detector.py",k,action,DATA,str((folder/action).relative_to(HOME))]
                else:
                    cmd=[SRC/"tsr_rc10_chain.py",root.name,k,action]
                with (folder/(action+".log")).open("xb") as log:
                    subprocess.run([sys.executable,"-Bu",*cmd],check=True,stdout=log,stderr=subprocess.STDOUT,
                                   env=dict(os.environ,CUDA_VISIBLE_DEVICES="0" if gpu else ""))
            state["reports"][k]=digest(folder/"comparison/report.json")
        mark("review_required")
    except BaseException as err:
        mark("blocked",failed=state["stage"],error=str(err)[:500])
        raise


if __name__=="__main__":
    local()
    if sys.argv[1]=="check":
        preflight()
        verify10(HOME/"data1",DATA,content=True)
        print("content verified",waiting(),flush=True)
    elif len(sys.argv)==2:
        queue(new_dir(HOME/sys.argv[1]))
    else:
        run,k,action=sys.argv[1:]
        require(k in ARMS and read(HOME/run/"status.json")["stage"]==k+"-"+action,"unregistered action")
        stage(HOME/run/k,k,action)
