"""One-shot, restartable, isolated P0 runner. No platform configuration writes."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from contextlib import contextmanager

CODE = Path(__file__).resolve().parent
PLATFORM = Path("/opt/ue5_synth/tools")


def require(ok, why):
    if not ok:
        raise ValueError(why)


@contextmanager
def exclusive(root):
    import fcntl
    with (root/".pipeline.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def child(script,*args):
    subprocess.run([sys.executable,"-B",str(CODE/script)]+list(map(str,args)),check=True)


def intake(root, config):
    from tsr_p0_import import import_frames
    from tsr_p0_routes import import_routes
    from tsr_p0_run import prepare
    from tsr_p0_scan import atomic, read
    params=read(config)
    prior=params.pop("retry_dir",None)
    if (root/"job.json").exists():
        prior_job=read(root/"job.json")
        params["expected_snapshot"]=prior_job.get("entry_snapshot",prior_job["snapshot"])
    frames,info=import_frames(**params)
    from rc10m_infer import VERSION
    require(info["model"] in (VERSION,"sk-tsr-v3"),"unverified source model")
    if prior is not None:
        from tsr_p0_finish import identity
        selection=import_routes(prior,frames,info["country"],info["source_job"])
        frames=selection.pop("retry_frames")
        require(frames, "no eligible retry records")
        info["entry_snapshot"]=info["snapshot"]
        info["snapshot"]=identity([info["entry_snapshot"],selection,frames])
        info["stages"]=dict(candidate=len(frames),unusable=info["detected"]-len(frames))
        record=root/"imported-routes.json"
        require(not record.exists() or read(record)==selection,"retry evidence changed")
        if not record.exists():
            atomic(record,selection)
    prepare(root,frames,info)


def launch(args):
    os.umask(0o077)
    workspace=args.workspace.resolve()
    require(Path("/data/tsr_p0_runs") in workspace.parents,"expected isolated /data/tsr_p0_runs workspace")
    require((args.source=="import")==bool(args.config) and (args.source=="truth")==bool(args.truth),
            "choose exactly one source with the corresponding parameters")
    require(re.fullmatch(r"[A-Za-z0-9_-]{1,80}",args.job),"invalid job identifier")
    workspace.mkdir(parents=True,exist_ok=True)
    require(not (workspace/args.job).is_symlink(),"unexpected link")
    root=workspace/args.job
    root.mkdir(exist_ok=True)
    runtime=workspace/"runtime"
    runtime.mkdir(exist_ok=True)
    for key in "HOME YOLO_CONFIG_DIR MPLCONFIGDIR XDG_CACHE_HOME".split():
        os.environ[key]=str(runtime)
    for key in "OMP OPENBLAS MKL NUMEXPR".split():
        os.environ[key+"_NUM_THREADS"]="1"
    os.environ.update(YOLO_OFFLINE="true",HF_HUB_OFFLINE="1",YOLO_AUTOINSTALL="false",
                      CUDA_CACHE_DISABLE="1",OPENCV_OPENCL_RUNTIME="disabled")
    os.chdir(workspace)
    sys.path.append(str(PLATFORM))
    from tsr_p0_scan import read, atomic, digest
    from tsr_p0_audit import audit
    from tsr_p0_package import readback
    with exclusive(root):
        request=dict(job=args.job,source=args.source,import_path=str(args.config or ""),
                     truth_path=str(args.truth or ""))
        config=root/"request.json"
        if config.exists():
            require(read(config)==request,"job identity conflict")
        else:
            atomic(config,request)
        receipt=root/"receipt.json"
        if not receipt.exists():
            if args.source=="ro":
                scan=workspace/"scan"
                child("tsr_p0_scan.py", scan)
                child("tsr_p0_run.py",root,"--scan",scan,"--prepare-only")
            elif args.source=="truth":
                require(args.truth,"missing truth input")
                if not args.truth.exists():
                    require(args.truth.parent==workspace,"new truth output must stay in workspace")
                    child("tsr_p0_truth.py",args.truth)
                child("tsr_p0_run.py",root,"--truth-input",args.truth,"--prepare-only")
            else:
                require(args.config,"import requires a trusted config")
                intake(root,args.config)
            child("tsr_p0_run.py",root)
        else:
            last=read(receipt)
            require(last["job_id"]==args.job and re.fullmatch("[0-9a-f]{64}",last["package_name"]),
                    "invalid previous receipt")
            require((args.source=="truth")== (last["mode"]=="formal"),"existing delivery scope mismatch")
            job=read(root/"job.json")
            if args.source=="ro":
                from tsr_p0_scan import TASK
                require(job["country"]=="RO" and job["source_job"]==TASK,"different source")
            elif args.source=="truth":
                require(digest(args.truth.read_bytes())==job["snapshot"],"changed truth input")
            else:
                current=read(args.config)
                require(all(job.get(k)==current.get(k) for k in ("source_job","country","model","cut")),
                        "changed import binding")
                for name,sha in job["inputs"].items():
                    path=Path(name)
                    require(not path.is_symlink() and (not path.exists() if sha is None else
                            digest(path.read_bytes())==sha),"changed review or import evidence")
            package=root/"packages"/last["package_name"]
            readback(package)
            # No reprocessing, republishing or overwriting a sealed batch.
            print("Reusing verified delivery",package.name,flush=True)
        if not receipt.exists() or not (root/"report.html").exists():
            cmd=[root,"--page",args.page]
            if args.exclude_samples:
                cmd.extend(["--exclude-samples",args.exclude_samples])
            if args.source=="truth":
                cmd.extend(["--truth-input",args.truth])
            child("tsr_p0_finish.py",*cmd)
        package=root/"packages"/read(receipt)["package_name"]
        findings=audit(root,package)
        require(findings["ok"],"audit failed")
        if (root/"audit.json").exists():
            require(read(root/"audit.json")==findings,"audit drift")
        else:
            atomic(root/"audit.json",findings)
        print(json.dumps(dict(audit=True,manifest=package.name,counts=findings["counts"]),sort_keys=True))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("workspace",type=Path)
    ap.add_argument("job")
    ap.add_argument("--source",choices=["ro","truth","import"],default="ro")
    ap.add_argument("--config",type=Path)
    ap.add_argument("--truth",type=Path)
    ap.add_argument("--page",type=Path,default=CODE/"index.html")
    ap.add_argument("--exclude-samples",type=Path)
    args=ap.parse_args()
    for key in ("config","truth","page","exclude_samples"):
        if getattr(args,key) is not None:
            setattr(args,key,getattr(args,key).resolve())
    launch(args)
