"""Freeze the trained real-data heads and calibrate on development sets before external replay."""
import json
import shutil
import sys
from pathlib import Path
import numpy as np
from tsr_acceptance import score
from tsr_v4_train import read,SOURCE_PIN,TEST_PIN,DINO
from tsr_v4 import grade,VERSION,COMPONENTS,PARENT,NEGATIVE_GAPS,validate
from tsr_country import digest
from tsr_rc3_fit import evidence
from tsr_v4_faces import KINDS


def freeze(old):
    prior=read(old/"policy.json")
    if prior["parent"]!=PARENT or prior["source"]!=SOURCE_PIN or prior["excluded"]!=TEST_PIN:
        raise ValueError("training or test identity changed")
    for file,sha in read("fit.json")["source_pins"].items():
        if digest(Path(file))!=sha:
            raise ValueError("changed supervision")
    for name in ("selected.json","edges.npz"):
        if digest(old/name)!=prior["artifacts"][name]:
            raise ValueError("old data mismatch")
        shutil.copyfile(old/name,name)
    context=Path(read(Path((old/"candidate.txt").read_text()))["backbones"][0])
    policy=dict(parent=PARENT,source=SOURCE_PIN,excluded=TEST_PIN,components=COMPONENTS,
        version=VERSION,negative_gaps=NEGATIVE_GAPS,encoder=prior["encoder"],
        previous_release=prior["previous_release"],parent_release=Path((old/"candidate.txt").read_text()).parent.name,
        context={f:digest(context/f) for f in ("model.safetensors","preprocessor_config.json","config.json")})
    rows=read("local-dev.json")
    def make(hit,values,rear):
        z=np.asarray(values)
        order=z.argsort()
        return dict(hit,face_kind=KINDS[order[-1]],face_margin=float(z[0]-max(z[1:])),
                    class_gap=float(z[order[-1]]-z[order[-2]]),rear_margin=float(rear))
    dev=read("real-training.json")
    indices=[i for i,r in enumerate(dev) if r["split"]=="dev"]
    x=np.load("real-features.npy")[indices]
    faces=evidence(x,np.load("faces.npz"))
    rear=evidence(x[:,:768]/.65,np.load("rear.npz"))
    checks=[(dev[i]["label"],make({},z,r[1]-r[0])) for i,z,r in zip(indices,faces,rear)]
    data=[(g,[make(h,h["real_logits"],h["rear_margin"]) for h in p]) for _,g,p in rows]
    base=score([(g,[dict(h,box=h["detector_box"]) for h in p if not h.get("detail")]) for g,p in data])
    options=[]
    for a in (.025,.05,.08,.12,.18,.25):
        for b in (.05,.12,.2,.32):
            if b<a:continue
            for t in (.35,.45,.55,.65,.75):
                params=dict(policy,primary_margin=a,detail_margin=b,detail_threshold=t)
                def valid(h):
                    return grade(dict(h),params)["decision"]=="front"
                metrics=score([(g,[h for h in p if (not h.get("detail") or h["score"]>=t) and valid(h)])
                               for g,p in data])
                p,r=metrics["iou50"]["p"],metrics["iou50"]["r"]
                frame=metrics["frame"]
                ok=all(metrics[level][k]>=base[level][k] for level in ("frame","iou50") for k in "pr")
                hard_p=sum(valid(h) for y,h in checks if y=="front")/sum(y=="front" for y,h in checks)
                hard_n=sum(not valid(h) for y,h in checks if y!="front")/sum(y!="front" for y,h in checks)
                options.append(((ok, 2*p*r/(p+r)+.30*hard_p+.45*hard_n),a,b,t,metrics["iou50"],frame,hard_p,hard_n))
    best=max(options,key=lambda row:row[0])
    Path("rc3-tuning.json").write_text(json.dumps(dict(base=base,options=options,best=best)))
    print("selected",best)
    artifacts=["faces.npz","rear.npz","edges.npz","supervision.json","selected.json","fit.json",
               "real-training.json","rc3-tuning.json","local-dev.json","challenge.json","selected-real.json"]
    policy.update(primary_margin=best[1],detail_margin=best[2],detail_threshold=best[3],
                  artifacts={n:digest(Path(n)) for n in artifacts})
    validate(policy)
    with open("policy.json","x") as f:
        json.dump(policy,f,sort_keys=True,indent=2)


if __name__=="__main__":
    from tsr_rc3_local import local_root
    local_root(Path.cwd())
    freeze(Path(sys.argv[1]))
