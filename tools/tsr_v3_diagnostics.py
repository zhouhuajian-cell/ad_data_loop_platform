"""Separate RO V2 error retention from independent GT metrics. Compare held-out triangle coverage."""
from collections import Counter
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import time
import subprocess
from PIL import Image
import torch
from tsr_v3_eval_candidate import BASE
from tsr_country import digest
from tsr_geometry import bounds
from tsr_mining import iou
from perception_engine import offline_sign_candidate
from tsr_training_guard import training_lease
from tsr_v3_mine import free


def load(path):
    return json.loads(Path(path).read_bytes())


def diagnose():
    import gc
    sources=load("sources.json")["selected"]
    ro=load("ro-diagnostic.json")
    if set(sources)&set(ro):
        raise RuntimeError("RO train leakage")
    targets={}
    for sha,row in sources.items():
        if row["split"]!="val":
            continue
        cc=row["country"]
        samples=targets.setdefault(cc,[])
        if len(samples)>=100:
            continue
        xml=Path("raw")/row["path"]
        objects=ET.parse(xml.with_suffix(".xml")).findall(".//TrafficSign/Object")
        triangles=[bounds(o.attrib) for o in objects if o.get("shape")=="TRIANGLE"]
        if triangles:
            samples.append((sha,xml,triangles))
    result={"diagnostic_only":True,"v2_error_sample":digest(Path("ro-diagnostic.json"))}
    for name,(model,sha) in [("v2",BASE["v2"]),("v3",("tsr_sign_global_v3.pt",load("trained.json")["sha"]))]:
        runner=offline_sign_candidate(model,sha)
        def predict(file,expected):
            if free()<1800 or digest(file)!=expected:
                raise ValueError("VRAM or input drift")
            with Image.open(file) as im:
                return runner.match([im])[0]
        result[name]={}
        for cc,rows in targets.items():
            stats=Counter()
            for img_sha,path,boxes in rows:
                hits=predict(path,img_sha)
                for box in boxes:
                    best=max((iou(box,h["box"]) for h in hits),default=0)
                    stats["targets"]+=1
                    stats["matched50"]+=int(best>=.50)
                    stats["matched75"]+=int(best>=.75)
                    stats["missed50"]+=int(best<.50)
            result[name][cc]=dict(stats)
        if name=="v3":
            stats=Counter()
            for img_sha,row in ro.items():
                hits=predict(Path(row["path"]),img_sha)
                for ref in row["refs"]:
                    tag=ref["subset"]+"_"+ref["kind"]
                    stats[tag+"_base"]+=1
                    stats[tag+"_retained"]+=int(any(iou(ref["box"],h["box"])>=.5 for h in hits))
            result["ro_v2_proposal_retention"]=dict(stats)
        del predict,runner
        gc.collect()
        torch.cuda.empty_cache()
    Path("diagnostic.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    while subprocess.run(["systemctl","is-active","--quiet","tsr-v3-chain"]).returncode==0:
        time.sleep(60)
    if not Path("gate.json").exists():
        raise RuntimeError("primary regression incomplete")
    with training_lease():
        torch.set_num_threads(2)
        torch.cuda.set_per_process_memory_fraction(.2)
        diagnose()
