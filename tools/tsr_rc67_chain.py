"""Unattended, pinned post-RC5 chain. No production service control or deployment."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import shutil

from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS
from tsr_rc5_chain import active, free
from tsr_rc5_detector import VERSION, DATA, write, check_manifest
from tsr_country import digest
from tsr_cascade import RC6, RC7, POLICY
from tsr_rc7_trt import TRT
from tsr_v4 import PARENT


def read(f):
    return json.loads(f.read_bytes())


def ready(rc5):
    state=read(rc5/"status.json")
    if state["stage"]!="review_required" or state.get("version")!=VERSION:
        raise ValueError("RC5 did not finish the independent replay")
    path=rc5/"external/report.json"
    if digest(path)!=state["report"]:
        raise ValueError("RC5 replay changed")
    report=read(path)
    model=rc5/"train/fit/weights/best.pt"
    if (report["weight"]!=digest(model) or state["weight"]!=report["weight"]
            or report["test"]!=PINS["holdout-all/test.json"] or report["version"]!=VERSION):
        raise ValueError("RC5 teacher mismatch")
    return report["weight"]


def reasons(item):
    issues={cc:bad for cc,bad in item["blockers"].items() if bad}
    temporal={cc:r["failed"] for cc,r in item["temporal"].items() if r["failed"]}
    if temporal:
        issues["temporal"]=temporal
    if item["missing_temporal"]:
        issues["missing_temporal"]=item["missing_temporal"]
    if item["phase"]=="trt" and item["parity"]["different"]:
        issues["trt_parity"]=item["parity"]["different"]
    baseline="teacher" if item["phase"]=="rc6" else None
    if baseline and item["throughput"]["temporal"]["fps"]<=item["throughput"][baseline]["fps"]:
        issues["throughput"]="not_faster_than_teacher"
    return issues


def environment(root):
    files=[p for p in root.glob("*.py")]
    for name in ("tsr_rc5_detector","tsr_rc5_chain","tsr_rc5_eval","tsr_rc4_summary","tsr_rc4_tiles",
                 "tsr_training_guard","tsr_mining","tsr_country","tsr_acceptance","tsr_rc3_road",
                 "tsr_rc4_full","tsr_v4","tsr_v3_mine","vin_reader"):
        if name=="vin_reader":
            files.append(Path("/opt/ad_mining/vin_reader.py"))
        else:
            import importlib.util
            files.append(Path(importlib.util.find_spec(name).origin))
    files.extend([root/"seq-1/index.json",root/"wheels/sources.json"])
    files.extend(f for f in (root/"trt").rglob("*") if f.is_file() and f.suffix!=".pyc")
    return {str(f.resolve()):digest(f) for f in files}


def run(root,v,rc4,rc5,unit,resume_pin=None):
    start=time.time()
    state=dict(rc6=RC6,rc7=RC7,trt=TRT,created=start,approved=[],validation_only=True,finished=[])
    def status(stage,**kw):
        state.update(stage=stage,updated=time.time())
        write(root/"status.json",dict(state,**kw))
    def task(name,script,argv,cuda=True):
        # Each stage gets a new process so CUDA allocations cannot leak into the next stage.
        if environment(root)!=code:
            raise RuntimeError("source changed during queue wait")
        if cuda:
            while True:
                try:
                    left=free()
                except (subprocess.SubprocessError,ValueError):
                    left=0
                if left>=9300:
                    break
                status("waiting_memory",next=name,free_mib=left)
                time.sleep(60)
        if shutil.disk_usage(root).free < 100*(1<<30):
            raise RuntimeError("local disk reserve")
        status(name)
        env=os.environ.copy()
        if not cuda:
            env["CUDA_VISIBLE_DEVICES"]=""
        with (root/(name+".log")).open("xb") as log:
            child=subprocess.Popen([sys.executable,"-Bu",str(root/script),*map(str,argv)],
                                   env=env,cwd=root,stdout=log,stderr=subprocess.STDOUT)
            if name=="trt-build":
                # TensorRT uses its own allocator. Stop only this isolated build process.
                try:
                    while child.poll() is None:
                        if free()<3200:
                            raise RuntimeError("TensorRT builder reserve")
                        time.sleep(.5)
                except BaseException:
                    if child.poll() is None:
                        child.kill()
                    child.wait()
                    raise
            if child.wait():
                raise RuntimeError(name+" failed: inspect local stage log")
        state["finished"].append(name)
    def replay(phase):
        task(phase+"-replay","tsr_cascade_eval.py",[phase,v,rc4,rc5,root])
        path=root/phase/"report.json"
        data=read(path)
        if (data["phase"]!=phase or data["teacher"]!=state["teacher"] or data["test"]!=PINS["holdout-all/test.json"]
                or data["sequence"]!=code[str(root/"seq-1/index.json")] or data["policy"]!=POLICY):
            raise ValueError("mismatched replay")
        blockers=reasons(data)
        if phase!="rc6":
            prior="rc6" if phase=="rc7" else "rc7"
            if data["throughput"]["temporal"]["fps"]<=state[prior+"_result"]["throughput"]["temporal"]["fps"]:
                blockers["throughput"]="not_faster_than_"+prior
        state[phase+"_result"]=dict(sha=digest(path),blockers=blockers,throughput=data["throughput"],
                                    mean_pool=data["countries"]["INT8"]["cascade"]["iou50"])
        status(phase+"-evaluated")
    try:
        if not unit.replace("-","").isalnum():
            raise ValueError("expected parent unit")
        code=environment(root)
        check_manifest(rc4/"full-gt")
        if digest(v/"tsr_sign_global_v3.pt")!=PARENT:
            raise ValueError("fast model changed")
        test=read(root/"kd-test-1/trained.json")
        onnx=read(root/"onnx-test-1/onnx.json")
        if (not onnx["smoke"] or onnx["weight"]!=test["best"] or test["mode"]!="cpu"
                or digest(root/"kd-test-1/fit/weights/best.pt")!=test["best"]):
            raise RuntimeError("student smoke verification missing")
        queue=dict(code=code,source=DATA,test=PINS["holdout-all/test.json"],unit=unit,policy=POLICY,
                   fast=PARENT,parent=digest(rc5/"queue.json"),validation_only=True)
        if resume_pin is None:
            with (root/"queue.json").open("x") as f:
                json.dump(queue,f,indent=2)
        else:
            if (read(root/"queue.json")!=queue or digest(root/"queue.json")!=resume_pin["queue"]
                    or digest(root/"student/pin.json")!=resume_pin["pin"]
                    or digest(root/"student/fit/weights/last.pt")!=resume_pin["last"]
                    or digest(root/"rc6/report.json")!=resume_pin["rc6"]
                    or digest(root/"kd-probe/trained.json")!=resume_pin["probe"]):
                raise ValueError("paused RC7 inputs changed")
            state.update(resume_pin["state"])
            if state["stage"]!="distill" or state["teacher"]!=ready(rc5):
                raise ValueError("invalid distillation state")
        while active(unit):
            status("waiting_rc5",parent=read(rc5/"status.json")["stage"])
            time.sleep(45)
        if digest(rc5/"queue.json")!=queue["parent"]:
            raise RuntimeError("RC5 job identity changed")
        state["teacher"]=ready(rc5)
        if resume_pin is None:
            replay("rc6")
            task("kd-probe","tsr_rc7_kd.py",["probe",v,rc4/"full-gt",rc5/"train",root/"kd-probe"])
        probe=read(root/"kd-probe/trained.json")
        if probe["status"]["peak_mib"]>5000 or probe["status"]["min_free_mib"]<3200:
            raise RuntimeError("distillation probe too close to GPU reserve")
        args=["fit",v,rc4/"full-gt",rc5/"train",root/"student"]
        if resume_pin is not None:
            args.append("--resume")
        task("distill-resumed" if resume_pin else "distill","tsr_rc7_kd.py",args)
        data=read(root/"student/trained.json")
        if data["teacher"]!=state["teacher"] or data["mode"]!="fit" or not data["status"]["informative"]:
            raise RuntimeError("unverified distillation")
        state["student"]=data["best"]
        replay("rc7")
        task("onnx-export","tsr_rc7_trt.py",["export",root/"student",root/"plan"],False)
        task("trt-build","tsr_rc7_trt.py",["build",root/"student",root/"plan"])
        replay("trt")
        status("review_required",requires=["independent negative samples","sequence coverage",
                                            "signed production release","real business acceptance"])
    except BaseException as exc:
        status("failed",error=str(exc)[:640],failed_stage=state.get("stage","preflight"))
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for k in ("v3","rc4","rc5"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--unit",required=True)
    a=parser.parse_args()
    root=local_root(Path.cwd())
    if (root/"queue.json").exists():
        raise FileExistsError("an experiment is already registered")
    run(root,local_root(a.v3),local_root(a.rc4),local_root(a.rc5),a.unit)
