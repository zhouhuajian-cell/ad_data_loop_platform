"""One-shot epoch 10 gate for the pinned RC5 run. Never modifies the running trainer's code."""
import csv
import hashlib
import json
import os
from decimal import Decimal
from pathlib import Path
import signal
import subprocess
import sys
import time

P, R = "metrics/precision(B)", "metrics/recall(B)"
POLICY = "rc5-e10-pr-v1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
Q = ROOT / "v4-rc5-20261227"
V = ROOT / "v3-ro-20261226"
W = ROOT / "v4-rc3-20261226"
Z = ROOT / "rc6-rc7-20261227"
X = ROOT / "tsr-recovery-rc8-20261227" / "chain01"
TRAIN = Q / "train"
FIT = TRAIN / "fit"
WEIGHTS = FIT / "weights"
UNIT = "tsr45-chain1"
WAITERS = ("tsr67-chain1", "tsr8-chain01")
PINS = {Q/"queue.json":"b165e243faa14c032470f7e08e39c2897257c26bb82fa914370f942c1329c529",
        TRAIN/"pin.json":"68ce92ab9ebe402139f535fd683a2adafd6b7a7187f2cb84056d21d6b84b6846",
        X/"queue.json":"1240952fb308c38766941c079f3c3196558a1a4109be209a4d314da8775533da",
        Z/"queue.json":"e437a10c037e9a8e096e7277f033aff73e996623ab9a1f1018d863daba73d559"}


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def decision(rows):
    require([int(r["epoch"]) for r in rows] == list(range(1, 11)), "need exact epochs 1..10")
    values = [[Decimal(r[k]) for k in (P, R)] for r in rows[-3:]]
    require(all(x.is_finite() and 0 <= x <= 1 for pair in values for x in pair), "bad metric")
    delta = [[b-a for a,b in zip(left,right)] for left,right in zip(values,values[1:])]
    return dict(policy=POLICY, stop=all(x < Decimal(".005") for pair in delta for x in pair),
                deltas_pp=[[str(x*100) for x in pair] for pair in delta], rows=rows[-3:])


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p, obj):
    tmp = p.with_suffix(".new")
    with tmp.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(p)


def cmd(*args):
    return subprocess.check_output(args, timeout=30, text=True).strip()


def ident(pid):
    p = Path("/proc")/str(pid)
    stat = (p/"stat").read_text().rsplit(")",1)[1].split()
    return dict(pid=pid, start=stat[19], cmd=(p/"cmdline").read_bytes().decode().strip("\0").split("\0"),
                cwd=str((p/"cwd").resolve(strict=True)), boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip())


def current(unit):
    return ident(int(cmd("systemctl","show",unit,"-p","MainPID","--value")))


def frozen():
    require(ROOT.resolve()==Path("/data/models/tsr_sign_global/runs") and
            cmd("findmnt","-n","-o","FSTYPE","-T",str(ROOT))=="ext4", "local storage")
    for p in [HERE,Q,TRAIN,FIT,WEIGHTS,V,W,Z,X]:
        require(p.resolve(strict=True)==p and p.stat().st_dev==ROOT.stat().st_dev,"unsafe path")
    require(all(os.statvfs(d).f_flag & os.ST_RDONLY for d in ("/mnt","/mnt/logs_new","/mnt/done_data_new")), "mounts")
    for p,h in PINS.items():
        require(sha(p)==h,"queue drift "+str(p))
    for name,h in read(Q/"queue.json")["scripts"].items():
        require(sha(Path(name))==h,"source drift "+name)
    spec=read(HERE/"session.json")
    require(sha(Path(__file__))==spec["code"],"gate changed")
    return spec


def live(spec):
    for unit in (UNIT,*WAITERS):
        require(current(unit)==spec[unit],"changed unit "+unit)
    t=spec["fit"]
    require(ident(t["pid"])==t and str(t["pid"]) in
            Path("/proc/{pid}/task/{pid}/children".format(**spec[UNIT])).read_text().split(),"changed trainer")
    require(read(Q/"status.json")["stage"]=="fit" and not read(TRAIN/"progress.json")["oom"]
            and not (TRAIN/"trained.json").exists() and not (Q/"external").exists(),"unexpected RC5 stage")
    require(read(X/"status.json")["stage"]=="waiting_for_teacher" and not (X/"held.json").exists()
            and read(Z/"status.json")["stage"]=="waiting_rc5","waiters not idle")


def validate(n,rows):
    import torch
    from tsr_rc5_detector import check_model
    torch.set_num_threads(1)
    last=sha(WEIGHTS/"last.pt")
    best=sha(WEIGHTS/"best.pt")
    require(last==sha(WEIGHTS/("epoch%d.pt"%(n-1))),"incomplete epoch")
    for key,h in (("last",last),("best",best)):
        ck=torch.load(WEIGHTS/(key+".pt"),map_location="cpu",weights_only=False)
        e=ck["epoch"]+1
        require(1<=e<=n and (key!="last" or e==n),"checkpoint epoch")
        require(ck["train_args"]["imgsz"]==1536 and ck["train_args"]["epochs"]==15
                and ck["optimizer"] and ck["ema"] is not None,"checkpoint metadata")
        check_model(ck["ema"])
        for k in (P,R):
            require(abs(float(rows[e-1][k])-ck["train_metrics"][k])<.00001,"metric mismatch")
        if key=="last":
            fitness=ck["best_fitness"]
        else:
            require(fitness==ck["train_metrics"]["fitness"] and h==sha(WEIGHTS/("epoch%d.pt"%(e-1))),
                    "not the trainer-selected best")
        del ck
    return dict(last=last,best=best,best_epoch=e,fitness=fitness)


def resume_waiters():
    spec=read(HERE/"session.json")
    for u in WAITERS:
        marker=HERE/(u+".paused")
        if marker.exists():
            p=spec[u]
            if ident(p["pid"])==p:
                os.kill(p["pid"],signal.SIGCONT)
            marker.unlink()


def swap(spec,record):
    # The original trainer has no external clean-stop API. Park only the two idle
    # successors across the transient unit replacement. No in-process mutation.
    launch=["systemd-run","--unit="+UNIT,"--working-directory="+str(Q),"--property=ReadOnlyPaths=/mnt "+str(HERE),
            "--setenv=CUDA_VISIBLE_DEVICES=0",*["--setenv="+kv for kv in spec["env"]],
            sys.executable,"-Bu",str(Path(__file__).resolve()),"replay"]
    try:
        for u in reversed(WAITERS):
            pid=spec[u]["pid"]
            p=Path("/proc")/str(pid)
            require(current(u)==spec[u] and len(list((p/"task").iterdir()))==1 and not
                    (p/"task"/str(pid)/"children").read_text().strip(),"busy successor")
            (HERE/(u+".paused")).touch(exist_ok=False)
            os.kill(pid,signal.SIGSTOP)
            time.sleep(.2)
            require((p/"stat").read_text().rsplit(")",1)[1].split()[0]=="T" and not
                    (p/"task"/str(pid)/"children").read_text().strip(),"pause failed")
        live(spec)
        require(sha(WEIGHTS/"last.pt")==record["last"] and sha(WEIGHTS/"best.pt")==record["best"]
                and read(TRAIN/"progress.json")["epoch"] in (10,11),"checkpoint advanced")
        cmd("systemctl","stop",UNIT)
        for _ in range(20):
            if subprocess.run(launch,timeout=20).returncode==0:
                break
            if cmd("systemctl","show",UNIT,"-p","ActiveState","--value")=="active":
                break
            time.sleep(1)
        else:
            raise RuntimeError("failed to start replay")
        for _ in range(60):
            if read(Q/"status.json")["stage"]=="replay":
                print("replay accepted",flush=True)
                return
            time.sleep(1)
        raise RuntimeError("replay startup timeout")
    finally:
        resume_waiters()


def replay(spec):
    from tsr_rc5_chain import record,wait_gpu
    from tsr_rc5_detector import VERSION
    d=read(HERE/"decision.json")
    require(d["stop"] and decision(history())["stop"] and d["code"]==spec["code"]
            and sha(FIT/"results.csv")==d["csv"] and not (Q/"external").exists(),"invalid decision")
    require(sha(WEIGHTS/"last.pt")==d["last"] and sha(WEIGHTS/"best.pt")==d["best"],"weight drift")
    require(not Path("/proc",str(spec["fit"]["pid"])).exists(),"trainer still running")
    info=dict(version=VERSION,mode="fit",validation_only=True,pin=PINS[TRAIN/"pin.json"],
              best=d["best"],last=d["last"],status=d["status"],early_stop=d)
    require(not (TRAIN/"trained.json").exists(),"already finalized")
    write(TRAIN/"trained.json",info)
    record(Q,"replay",early_stop=POLICY)
    try:
        wait_gpu(Q,"replay")
        record(Q,"replay",early_stop=POLICY)
        with (Q/"replay.log").open("xb") as f:
            subprocess.run([sys.executable,"-Bu",str(Q/"tsr_rc5_eval.py"),str(V),str(W),str(TRAIN),
                            str(Q/"external")],stdout=f,stderr=subprocess.STDOUT,check=True)
        report=read(Q/"external/report.json")
        require(report["weight"]==d["best"] and not report["approved"],"invalid replay")
        record(Q,"review_required",size=1536,weight=d["best"],report=sha(Q/"external/report.json"),
               blockers=report["blockers"],early_stop=POLICY)
    except Exception as exc:
        record(Q,"failed",error=str(exc))
        raise


def history():
    with (FIT/"results.csv").open() as f:
        return list(csv.DictReader(f))


def run(mode):
    spec=frozen()
    if mode=="replay":
        return replay(spec)
    live(spec)
    rows=history()
    if mode=="check":
        print(validate(len(rows),rows))
        return
    require(mode=="watch","mode")
    print("waiting for epoch 10",flush=True)
    while not (WEIGHTS/"epoch9.pt").exists():
        live(spec)
        require(read(TRAIN/"progress.json")["epoch"]<=11,"missed window")
        time.sleep(15)
    time.sleep(6)
    rows=history()
    result=decision(rows)
    if result["stop"]:
        spec=frozen()
        live(spec)
        state=read(TRAIN/"progress.json")
        require(state["epoch"] in (10,11) and state["steps"]==63694 and
                state["batches"]<=10*63694+2000 and not state["oom"],"outside epoch boundary")
        result.update(validate(10,rows),code=spec["code"],csv=sha(FIT/"results.csv"),
                      status=dict(state,epoch=10,batches=10*63694),observed_progress=state)
    write(HERE/"decision.json",result)
    print(result,flush=True)
    if result["stop"]:
        swap(spec,result)


if __name__=="__main__":
    if sys.argv[1]=="cleanup":
        resume_waiters()
    else:
        run(sys.argv[1])
