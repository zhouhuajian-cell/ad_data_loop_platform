"""Paired, read-only test on source-stratified YOLO annotations, with independent IPC workers."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

LABELS=("speed_limit","prohibition","warning","mandatory","guide","signal","crosswalk")


def worker(root, dataset, images):
    sys.path.insert(0,str(root/"tools"))
    import cv2
    import numpy as np
    import perception_engine as engine
    import perception_pipeline as core
    cv2.setNumThreads(1)
    detector=engine.detector(core.SIGN_MODEL)
    if tuple(detector.names[i] for i in range(len(detector.names)))!=LABELS:
        raise ValueError("model vocabulary changed")
    predictions={}
    for i in range(0,len(images),4):
        keys,inputs=[],[]
        for name in images[i:i+4]:
            raw=(dataset/"images"/"val"/name).read_bytes()
            keys.append(hashlib.sha256(raw).hexdigest())
            inputs.append(cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR))
        results=detector.predict(inputs,imgsz=960,conf=.25,verbose=False)
        if len(results)!=len(keys):
            raise ValueError("incomplete detection")
        for key,result in zip(keys,results):
            if key in predictions:
                continue
            by_class={k:[] for k in LABELS}
            for box,c in zip(result.boxes.xyxyn.tolist(),result.boxes.cls.tolist()):
                by_class[LABELS[int(c)]].append(box)
            predictions[key]=by_class
    print(json.dumps(dict(build=core.release_id(),predictions=predictions)))


def infer(root, dataset, images):
    with tempfile.TemporaryDirectory() as tmp:
        sock=Path(tmp)/"detector.sock"
        env=dict(os.environ,PERCEPTION_SOCKET=str(sock),PERCEPTION_REQUIRE_SERVICE="1",
                 PERCEPTION_GPU_FRACTION=".46",TOKENIZERS_PARALLELISM="false")
        service=subprocess.Popen([sys.executable,"-B","perception_server.py"],cwd=root/"tools",env=env,
                                 stdout=sys.stderr)
        try:
            for _ in range(300):
                if service.poll() is not None:
                    raise RuntimeError("service startup failed")
                if sock.is_socket():
                    break
                time.sleep(.1)
            raw=subprocess.check_output([sys.executable,"-B",str(Path(__file__).resolve()),
                "--worker",str(root),str(dataset)],env=env,input=json.dumps(images),text=True)
            return json.loads(raw)
        finally:
            service.terminate()
            service.wait(30)


def evaluate(old, new, dataset, output, per_source):
    sys.path.insert(0,str(new/"tools"))
    from perception_validation import score,digest
    files=sorted((dataset/"images"/"val").glob("*.jpg"),
                 key=lambda p:hashlib.sha256(p.name.encode()).digest())
    selected=[]
    for group in ("bddlight","gtsdb","mtsdfull","rtsdfull","ru","ownf","starline","sign"):
        choices=[p.name for p in files if p.name.startswith(group+"_")
                 and (dataset/"labels"/"val"/(p.stem+".txt")).is_file()]
        selected.extend(choices[:per_source])
    if len(selected)!=per_source*8:
        raise ValueError("incomplete source strata")
    output.mkdir(parents=True,exist_ok=False)
    contract="tsr7-val-960-conf.25-iou.5"
    with open("/data/render_hybrid/.objtask.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for role,root in (("baseline",old),("candidate",new)):
            record=infer(root,dataset,selected)
            record.update(contract=contract,sha256=digest(record["predictions"]))
            (output/(role+".json")).write_text(json.dumps(record))
    # Both prediction files are closed before reading ground truth.
    rows={}
    for name in selected:
        key=hashlib.sha256((dataset/"images"/"val"/name).read_bytes()).hexdigest()
        truth={k:[] for k in LABELS}
        for line in (dataset/"labels"/"val"/(Path(name).stem+".txt")).read_text().splitlines():
            c,x,y,w,h=map(float,line.split())
            if not c.is_integer() or not 0<=c<len(LABELS):
                raise ValueError("invalid class")
            truth[LABELS[int(c)]].append([max(0,x-w/2),max(0,y-h/2),min(1,x+w/2),min(1,y+h/2)])
        if key in rows and truth!=rows[key]["truth"]:
            raise ValueError("conflicting annotations")
        rows[key]=dict(sha256=key,split="regression",group=name.split("_")[0],
                       source=name.split("_")[0],truth=truth)
    a,b=[json.loads((output/(role+".json")).read_text()) for role in ("baseline","candidate")]
    policy=dict(classes=LABELS,unit="box")
    def measure(entries):
        return score(entries,*[{r["sha256"]:x["predictions"][r["sha256"]] for r in entries}
                                for x in (a,b)],policy,"regression")
    report=measure(list(rows.values()))
    report["sources"]={s:measure([r for r in rows.values() if r["source"]==s])["by_label"]
                       for s in sorted({r["source"] for r in rows.values()})}
    (output/"report.json").write_text(json.dumps(report))
    print(len(rows),"unique frames",a["sha256"]==b["sha256"],"exact prediction parity")
    for k,v in report["by_label"].items():
        print(k,v["all"])


if __name__=="__main__":
    if sys.argv[1:2]==["--worker"]:
        worker(Path(sys.argv[2]),Path(sys.argv[3]),json.load(sys.stdin))
    else:
        p=argparse.ArgumentParser()
        for name in ("old","new","dataset","out"):
            p.add_argument(name,type=Path)
        p.add_argument("--per-source",type=int,default=40)
        args=p.parse_args()
        evaluate(args.old.resolve(),args.new.resolve(),args.dataset.resolve(),args.out,args.per_source)
