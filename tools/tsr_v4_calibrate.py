"""Set a policy using only training-side frames and held-out development crops."""
import json
import sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from tsr_v4_train import read,load_frames,DINO,SOURCE_PIN,TEST_PIN
from tsr_v4 import Signs,select,VERSION,COMPONENTS,PARENT,faces,edges,NEGATIVE_GAPS,grade
from tsr_training_guard import training_lease
from tsr_country import digest
from tsr_acceptance import score
from tsr_v3_mine import free
import perception_engine


def proposals(v):
    import torch
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    torch.cuda.set_per_process_memory_fraction(.28)
    base=v/"tsr_sign_global_v3.pt"
    if digest(base)!=PARENT:
        raise ValueError("parent changed")
    d=perception_engine.detector(base)
    policy=dict(version=VERSION,components=COMPONENTS,parent=PARENT,negative_gaps=NEGATIVE_GAPS,detail_threshold=.35,primary_margin=0.,detail_margin=0.)
    runner=Signs(d,faces.FaceVerifier("faces.npz",DINO,"cuda",rear="rear.npz"),edges.EdgeRefiner("edges.npz"),policy)
    data=[]
    for key,im,boxes in load_frames(v,"dev"):
        if len(data)%25==0 and free()<2000:
            raise RuntimeError("insufficient reserve")
        hits=runner.collect(Image.fromarray(im[:,:,::-1]))
        data.append([key,[dict(box=x) for x in boxes],hits])
    if d.predictor.device.type!="cuda":
        raise RuntimeError("expected CUDA")
    Path("development.json").write_text(json.dumps(data))


def choose():
    rows=read("development.json")
    selected=read('selected.json')
    assert {k for k,g,h in rows}=={k for k,item in selected.items() if item['subset']=='dev'}
    base=score([(gt,[dict(h,box=h["detector_box"]) for h in pred if not h.get("detail")]) for k,gt,pred in rows])
    print('base',base['iou50'],base['frame'])
    scored=[]
    for a in [.12,.24,.32,.4,.48,.56]:
        for b in [.45,.55,.65,.75]:
            for t in [.35,.45,.55,.65,.70,.75,.80,.85,.90]:
                if a>b:
                    continue
                opt=dict(primary_margin=a,detail_margin=b,detail_threshold=t)
                pairs=[(gt,select([grade(dict(h),dict(opt,negative_gaps=NEGATIVE_GAPS)) for h in pred],opt,include_review=False)) for k,gt,pred in rows]
                stats=score(pairs)
                metric=stats["iou50"]
                # Require development recall to hold where possible, then favor precision.
                gain=metric["tp"]-base["iou50"]["tp"]
                frame=stats["frame"]["tp"]-base["frame"]["tp"]
                safe=(metric["p"]>=base["iou50"]["p"] and stats["frame"]["p"]>=base["frame"]["p"])
                utility=(gain>=0 and frame>=0 and safe,gain>=0 and frame>=0,
                         metric["p"]+.25*metric["r"],stats["iou75"]["r"])
                scored.append((utility,opt,metric,stats["frame"]))
    best=max(scored,key=lambda item:item[0])
    print("selected",best)
    Path("tuning.json").write_text(json.dumps(dict(base=base,grid=scored)))
    files=['faces.npz','edges.npz','rear.npz','rear-fit.json','supervision.json','selected.json','development.json','tuning.json','review.json']
    policy=dict(version=VERSION,components=COMPONENTS,parent=PARENT,negative_gaps=NEGATIVE_GAPS,source=SOURCE_PIN,excluded=TEST_PIN,
                artifacts={name:digest(Path(name)) for name in files},
                encoder={n:digest(DINO/n) for n in ("model.safetensors","config.json")},**best[1])
    Path("policy.json").write_text(json.dumps(policy,sort_keys=True,indent=2))


def inherit(previous):
    """Freeze RC2 before testing, retaining the actual RC1 classifier and operating point."""
    import shutil
    manifest=Path((previous/"candidate.txt").read_text())
    prior=read(previous/"policy.json")
    if (prior["version"]!="tsr-global-4.0-rc1" or prior["parent"]!=PARENT
            or digest(manifest)!=manifest.parent.name
            or digest(previous/"policy.json")!=read(manifest)["v4"]["policy"]["sha256"]):
        raise ValueError("previous RC1 snapshot changed")
    if Path("policy.json").exists():
        raise FileExistsError("use a new candidate directory")
    for name,pin in prior["artifacts"].items():
        if Path(name).name!=name or digest(previous/name)!=pin:
            raise ValueError("unexpected RC1 artifact")
        shutil.copyfile(previous/name,name)
        if digest(Path(name))!=pin:
            raise ValueError("RC1 artifact changed during copy")
    for name in ("rear.npz","rear-fit.json"):
        prior["artifacts"][name]=digest(Path(name))
    prior.update(negative_gaps=NEGATIVE_GAPS,version=VERSION,components=COMPONENTS,
                 previous_release=manifest.parent.name)
    Path("policy.json").write_text(json.dumps(prior,sort_keys=True,indent=2))


if __name__=="__main__":
    if VERSION=="tsr-global-4.0-rc3":
        raise SystemExit("V4 RC3 uses tsr_rc3_develop.py and tsr_rc3_freeze.py, not legacy calibration")
    if sys.argv[1]=="inherit":
        inherit(Path(sys.argv[2]))
        sys.exit(0)
    if sys.argv[1]=="predict":
        with training_lease():
            proposals(Path(sys.argv[2]))
    choose()
