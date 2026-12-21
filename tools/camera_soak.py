"""Isolated real-frame GND render/export soak. Never enqueue a production job."""
import argparse, json, time, shutil, fcntl
from pathlib import Path
import cv2
from gnd_lane_delivery import pair, repaint, render
from delivery_export import export_job
from verify_camera_release import verify


def run(root,work,target):
    work.mkdir(parents=True,exist_ok=True)
    lock=(work/"run.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    cv2.setNumThreads(1)
    seen=set()
    packages=[]
    for p in sorted((work/"packages").glob("GND/*/export_manifest.json")):
        verify([("qa",p)])
        packages.append(p)
        for row in json.loads((p.parent/"pixel_audit.json").read_bytes())["frames"]:
            digest=row["source_pixels_sha256"]
            if digest in seen:raise ValueError("duplicate across batches")
            seen.add(digest)
    def log(**fields):
        with (work/"progress.jsonl").open("a") as out:
            print(json.dumps(dict(time=time.time(),verified=len(seen),**fields)),file=out,flush=True)
    log(event="start")
    for src in sorted(root.glob("*/seg_lane")):
        source=src.parent
        done={r["frame"] for p in packages for m in [json.loads(p.read_bytes())]
              if m["provenance"]["source_path"]==str(source) for r in m["frames"]}
        pending=[]
        for f in sorted(src.glob("*.png")):
            if len(seen)>=target:break
            if f.stem in done:continue
            if (work/"pause").exists():return log(event="paused")
            if shutil.disk_usage(work).free<150*1024**3:raise RuntimeError("disk reserve")
            try:
                im,gt=pair(source,f.stem)
                repaint(cv2.imread(str(im)),cv2.imread(str(gt)))
            except ValueError as exc:
                log(event="reject",path=str(f),reason=str(exc))
                continue
            pending.append(f.stem)
            if len(pending)<min(100,target-len(seen)):continue
            out=work/("gndtask_soak_"+str(time.time_ns()))
            start=time.time()
            render(source,out,pending)
            result=export_job("gnd",str(out),str(work/"packages"),mode="formal",camera=True)
            if not result["ok"]:raise RuntimeError(str(result)[:500])
            p=Path(result["manifest"])
            verify([("qa",p)])
            rows=json.loads((p.parent/"pixel_audit.json").read_bytes())["frames"]
            digests={r["source_pixels_sha256"] for r in rows}
            if len(digests)!=len(pending) or digests & seen:raise ValueError("repeat")
            seen.update(digests)
            packages.append(p)
            log(event="verified",seconds=time.time()-start,manifest=str(p))
            pending=[]
        if len(seen)>=target:break
    if len(seen)<target:raise RuntimeError("insufficient distinct frames")
    log(event="complete",totals=verify([("qa",p) for p in packages]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("work",type=Path)
    parser.add_argument("--target",type=int,default=10000)
    a=parser.parse_args()
    run(a.source.resolve(),a.work.resolve(),a.target)
