"""Isolated GPU benchmark. Never open production task databases for writing."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

import numpy as np

TOOLS = Path(__file__).resolve().parent
clock = time.perf_counter


def emit(**data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


def profile(name, fn, iterations, count=1):
    started = clock()
    fn()
    first = clock() - started
    samples = []
    for _ in range(iterations):
        t = clock()
        fn()
        samples.append(clock() - t)
    emit(op=name, first_ms=round(1000*first,1), batch=count, calls=iterations,
         median_ms=round(1000*np.median(samples),2), p95_ms=round(1000*np.percentile(samples,95),2),
         fps=round(count*iterations/sum(samples),2))


def run_worker(args):
    import cv2
    import torch
    import bump_stream
    import frame_screen as fs
    import perception_engine as engine
    import perception_pipeline as core
    import perception_rpc as rpc
    import source_frames

    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    paths = json.loads(args.manifest.read_bytes())
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("invalid frame manifest")
    if args.mode == "scan":
        cfg = dict(mode="object", project="", directory=str(Path(paths[0].split("/.ad-ref")[0]).parent),
                   group="", labels=["减速带"], reuse_tags=False, expand=True, detector="yolov8l-worldv2.pt",
                   confidence=.35, stride=1, per_second=False, goals={}, limit=0)
        bump_stream.enable_installed_router(cfg)
        with tempfile.TemporaryDirectory() as work:
            fs.ROOT=folder=Path(work)
            fs.inputs=lambda cfg: iter(paths)
            latencies=[]
            from screen_timing import ScanTiming
            update = ScanTiming.update
            def tick(self,status,now):
                latencies.append(now-self.samples[-1][0])
                return update(self,status,now)
            ScanTiming.update=tick
            status=dict(state="running", scanned=0, matched=0, duplicates=0,
                        unreadable=0, created=time.time(), started_at=time.time())
            start=clock()
            fs.screen(folder,cfg,status)
            dt=clock()-start
            assert status["scanned"]==len(paths) and not status["unreadable"] and cfg.get("bump_fusion")
            rows=fs.load(folder/"rows.json")
            report = {}
            if args.reference:
                baseline = {r["sha256"] for r in fs.load(args.reference)}
                observed = {r["sha256"] for r in rows}
                report = dict(reference=len(baseline),same=len(baseline&observed),
                              removed=len(baseline-observed),added=len(observed-baseline))
            emit(op="scan", videos=len({p.split("/.ad-ref")[0] for p in paths}),
                 run_seconds=round(dt,2),with_init_fps=round(len(paths)/dt,2),fusion=cfg["bump_fusion"],
                 first_batch_ms=round(1000*latencies[0]), batches=len(latencies),
                 median_batch_ms=round(1000*np.median(latencies[1:]),1),
                 p95_batch_ms=round(1000*np.percentile(latencies[1:],95),1),
                 **{k:status[k] for k in ("fps","scanned","matched","duplicates","unreadable","scan_seconds")},**report)
    else:
        images = [cv2.resize(source_frames.bgr(p),(1280,720),interpolation=cv2.INTER_AREA)
                  for p in paths[:4]]
        profile("health", lambda:rpc.call("health"),30)
        if args.mode == "objects":
            for label,weight in (("object",core.OBJECT_MODEL),("sign",core.SIGN_MODEL)):
                model=engine.detector(weight)
                for n in [1,4]:
                    profile(label,lambda:model.predict(images[:n],imgsz=960,conf=.25,verbose=False),30,n)
        else:
            from PIL import Image
            from gnd_clip_world import Segmenter
            from gnd_taxonomy import catalog
            image=Image.fromarray(images[0][:,:,::-1])
            lane=engine.lane_fork()
            profile("lane_fork",lambda:lane.source_hits(image),20)
            paint=engine.road_paint([k for k,v in catalog().items() if v["trial"]])
            profile("paint",lambda:paint.match([image]),20)
            profile("unet",lambda:engine.marking_mask(images[0]),20)
            segment=Segmenter()
            profile("road_mask",lambda:segment.masks(images[0]),15)
    emit(counts=rpc.call("health")[0]["counts"])


def run(args):
    import fcntl
    import perception_runtime
    import perception_pipeline as core
    with open("/data/render_hybrid/.objtask.lock","a") as lock, tempfile.TemporaryDirectory() as tmp:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        sock=perception_runtime.bind(tmp)
        start=clock()
        env=dict(os.environ,PERCEPTION_GPU_FRACTION="0.46")
        child=subprocess.Popen([sys.executable,"-Bu","perception_server.py"],cwd=TOOLS,env=env)
        samples=[]
        stop=threading.Event()
        def monitor():
            while not stop.is_set():
                out=subprocess.check_output(["nvidia-smi","--query-compute-apps=pid,used_memory",
                                             "--format=csv,noheader,nounits"],text=True)
                for line in out.splitlines():
                    pid,mem=line.split(",")
                    if pid.strip()==str(child.pid) and mem.strip().isdigit():
                        samples.append(int(mem))
                stop.wait(.35)
        thread=threading.Thread(target=monitor,daemon=True)
        thread.start()
        try:
            for i in range(400):
                if sock.is_socket():break
                if child.poll() is not None:raise RuntimeError("engine unavailable")
                time.sleep(.05)
            import perception_rpc as rpc
            rpc.call("health")
            emit(build=core.release_id(),engine_ready_s=round(clock()-start,2),pid=child.pid,mode=args.mode)
            subprocess.run([sys.executable,"-Bu",__file__,*sys.argv[1:],"--worker"],check=True)
        finally:
            stop.set()
            thread.join(5)
            child.terminate()
            child.wait(30)
            emit(mode=args.mode,service_peak_mib=max(samples,default=None),samples=len(samples))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["objects","gnd","scan"])
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--reference",type=Path)
    parser.add_argument("--worker",action="store_true",help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.worker:
        run_worker(args)
    else:
        run(args)
