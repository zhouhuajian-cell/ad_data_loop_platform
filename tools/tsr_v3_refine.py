"""Separate secondary experiment. Source V3 remains frozen, and all evaluation folders are disjoint."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time


def read(file):
    return json.loads(Path(file).read_bytes())


def sha(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def wait(unit, artifact):
    while subprocess.run(["systemctl","is-active","--quiet",unit]).returncode==0:
        time.sleep(45)
    if not Path(artifact).is_file():
        raise RuntimeError("missing "+artifact)


def prepare():
    from tsr_mining import CLASSES
    from PIL import Image
    root=Path.cwd()
    original=root.parent
    data=read("screen.json")
    if data["source"]!=sha("copies.jsonl"):
        raise ValueError("changed weak manifest")
    blocked=set(read("../sources.json")["selected"])
    for items in read("../holdout-all/test.json").values():
        blocked.update(row["sha"] for row in items)
    pool=root/"supplement"
    ims=pool/"images"/"train"
    targets=pool/"labels"/"train"
    ims.mkdir(parents=True,exist_ok=True)
    targets.mkdir(parents=True,exist_ok=True)
    for row in data["accepted"]:
        f=Path(row["path"])
        if row["sha"] in blocked or sha(f)!=row["sha"] or root not in f.resolve().parents:
            raise ValueError("changed or overlapping weak label")
        blocked.add(row["sha"])
        dst=ims/(row["sha"]+".jpg")
        if not dst.exists():
            os.link(f,dst)
        elif not os.path.samefile(f,dst):
            raise ValueError("stale weak image")
        with Image.open(f) as img:
            w,h=img.size
        lines=[]
        for item in row["targets"]:
            x,y,u,v=item["box"]
            lines.append(f'{CLASSES.index(item["tsr_class"])} {(x+u)/2/w:.7f} {(y+v)/2/h:.7f} {(u-x)/w:.7f} {(v-y)/h:.7f}')
        (targets/(row["sha"]+".txt")).write_text("\n".join(lines)+"\n")
    # At least 95% of each epoch remains the fixed primary training set.
    count=len(data["accepted"])
    training=[str(original/"dataset/images/train")]
    if count:
        if count>len(list(Path("../dataset/images/train").glob("*.jpg")))/19:
            raise ValueError("weak samples exceed declared ratio")
        if len(list(ims.glob("*.jpg")))!=count:
            raise ValueError("weak sample count mismatch")
        training.append(str(ims))
    cfg=dict(path=str(root),train=training,val=str(original/"dataset/images/val"),names=list(CLASSES))
    Path("refine.yaml").write_text(json.dumps(cfg))
    print("accepted weak examples",count,flush=True)


def train():
    import torch
    from ultralytics import YOLO
    from tsr_box_fit import refine_boxes
    from tsr_v3_mine import free
    from tsr_training_guard import training_lease
    from tsr_v3_train_candidate import dump
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    parent=Path("../tsr_sign_global_v3.pt")
    if sha(parent)!=read("../trained.json")["sha"]:
        raise ValueError("unexpected parent")
    pin=dict(version="tsr-global-3.0-rc2",parent=sha(parent),weak=sha("screen.json"),
             base=sha("../global-pin.json"),config=sha("refine.yaml"),loss=sha("tsr_box_fit.py"),
             code=sha(__file__),training_gate="candidate_only")
    dest=Path("refine-pin.json")
    if dest.exists() and read(dest)!=pin:
        raise ValueError("refinement resume pin changed")
    dump(dest,pin)
    with training_lease(),refine_boxes():
        torch.cuda.set_per_process_memory_fraction(.43)
        torch.set_num_threads(2)
        status=dict(batches=0,min_free_mib=free())
        def monitor(t):
            status["batches"]+=1
            if status["batches"]%50==1:
                available=free()
                status.update(epoch=t.epoch+1,updated=time.time(),min_free_mib=min(status["min_free_mib"],available))
                dump(Path("progress.json"),status)
                if available<1900:
                    raise RuntimeError("low memory")
        def guard(t):
            if free()<2500:
                raise RuntimeError("low validation margin")
        last=Path("fit/weights/last.pt")
        model=YOLO(str(last if last.is_file() else parent))
        model.add_callback("on_train_batch_end",monitor)
        model.add_callback("on_val_start",guard)
        if last.exists():
            model.train(resume=True,device=0)
        else:
            model.train(data=str(Path("refine.yaml").resolve()),project=str(Path.cwd()),
                        name="fit",exist_ok=True,epochs=3,imgsz=960,batch=3,workers=4,device=0,
                        amp=True,cache=False,optimizer="AdamW",lr0=.00008,lrf=.1,cos_lr=True,
                        warmup_epochs=.2,warmup_bias_lr=0.,box=9.,dfl=2.,fliplr=0.,mosaic=0.,
                        degrees=0.,scale=.12,translate=.03,patience=3,seed=20261226,plots=False,
                        verbose=False)
        shutil.copyfile("fit/weights/best.pt","tsr_sign_global_v3_rc2.pt")
        dump(Path("trained.json"),dict(version=pin["version"],pin=sha(dest),
             sha=sha("tsr_sign_global_v3_rc2.pt"),validation_only=True))


def compare():
    from tsr_training_guard import training_lease
    from tsr_v3_eval_candidate import evaluate
    from tsr_size_report import geometry
    from tsr_v3 import blockers
    import torch
    root=Path.cwd()
    model=root/"tsr_sign_global_v3_rc2.pt"
    os.chdir(root.parent)
    with training_lease():
        torch.cuda.set_per_process_memory_fraction(.20)
        evaluate({"v3_rc2":(str(model),read(root/"trained.json")["sha"])})
        from perception_engine import offline_sign_candidate
        from tsr_mining import iou
        from tsr_v3_mine import free
        from PIL import Image
        from collections import Counter
        import gc
        gc.collect()
        torch.cuda.empty_cache()
        runner=offline_sign_candidate(str(model),read(root/"trained.json")["sha"])
        stats=Counter()
        for i,(key,row) in enumerate(read("ro-diagnostic.json").items()):
            if i%20==0 and free()<1800:
                raise RuntimeError("diagnostic GPU headroom")
            if sha(row["path"])!=key:
                raise ValueError("RO diagnostic source drift")
            with Image.open(row["path"]) as image:
                hits,=runner.match([image])
            for ref in row["refs"]:
                tag=ref["subset"]+"_"+ref["kind"]
                stats[tag+"_base"]+=1
                stats[tag+"_retained"]+=int(any(iou(ref["box"],h["box"])>=.5 for h in hits))
        (root/"ro-retention.json").write_text(json.dumps(stats,indent=2))
        del runner
        gc.collect()
        torch.cuda.empty_cache()
    test=read("holdout-all/test.json")
    report={}
    for cc,rows in test.items():
        scores={}
        for ver in ("production","v1","v2","v3","v3_rc2"):
            if read(ver+".json")["test"]!=sha("holdout-all/test.json"):
                raise ValueError("changed test set")
            pred=read(ver+"-"+cc+".json")
            if set(pred)!={r["sha"] for r in rows}:
                raise ValueError("incomplete prediction")
            scores[ver]=geometry([(r["objects"],pred[r["sha"]]) for r in rows])
        issues={}
        for ver in ("production","v1","v2","v3"):
            issues[ver]=blockers(scores[ver],scores["v3_rc2"])
            for level in ("iou75","iou85"):
                for key in ("p","r"):
                    old,new=scores[ver][level][key],scores["v3_rc2"][level][key]
                    if old is None or new is None or new<old:
                        issues[ver].append(level+"_"+key)
            for field in ("abs_width_error","abs_height_error","edge_px","center_px"):
                old,new=scores[ver][field],scores["v3_rc2"][field]
                if not old or not new or any(new[k]>old[k] for k in ("mean","p90")):
                    issues[ver].append(field)
        report[cc]=dict(metrics=scores,blockers=issues)
    (root/"comparison.json").write_text(json.dumps(dict(released=False,countries=report),indent=2))


def main():
    if len(sys.argv)>1:
        {"prepare":prepare,"train":train,"compare":compare}[sys.argv[1]]()
        return
    wait("tsr-v3-weak","screen.json")
    subprocess.run([sys.executable,"-Bu",__file__,"prepare"],check=True)
    wait("tsr-v3-chain","../gate.json")
    while subprocess.run(["systemctl","is-active","--quiet","tsr-v3-diagnostics"]).returncode==0:
        time.sleep(45)
    if not Path("trained.json").exists():
        with open("refine.log","ab") as log:
            subprocess.run([sys.executable,"-Bu",__file__,"train"],check=True,stdout=log,stderr=log)
    subprocess.run([sys.executable,"-Bu",__file__,"compare"],check=True)


if __name__=="__main__":
    main()
