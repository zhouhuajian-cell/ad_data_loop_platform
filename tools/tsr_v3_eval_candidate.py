"""Fixed-threshold evaluation via the same SDK for the deployed and candidate detectors."""
from pathlib import Path
import json
import sys
import fcntl
import gc
import os
from PIL import Image
import perception_engine
from tsr_country import digest
from tsr_acceptance import score
from tsr_v3 import blockers
from tsr_v3_mine import free
from tsr_v3_freeze import COUNTRIES

BASE = {"production": ("/opt/ad_mining/tsr_sign.pt","4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd"),
        "v1": ("../../tsr_sign_global.pt","e61f12a7eb96e737d36c8b8d048a7d18e70d1421dca670818742c64233d81e36"),
        "v2": ("../../tsr_sign_global_v2.pt","a9cc596b2898ef8564a1796630b702336254accc714c3573db8568c3630a7c0e")}


def evaluate(models):
    import torch
    torch.set_num_threads(2)
    if free()<3000:
        raise RuntimeError("insufficient headroom")
    torch.cuda.set_per_process_memory_fraction(1050*1024**2/torch.cuda.get_device_properties(0).total_memory)
    root = Path("holdout-all")
    test = root/"test.json"
    pin = digest(test)
    items = json.loads(test.read_bytes())
    assert set(items)==set(COUNTRIES)
    for label,(file,sha) in models.items():
        runner = perception_engine.offline_sign_candidate(file,sha)
        report = dict(test=pin,sha=sha,policy="primary-only-960-0.35",countries={})
        for cc in COUNTRIES:
            pairs = []
            outputs = {}
            for i,row in enumerate(items[cc]):
                if i%20==0 and free()<1700:
                    raise RuntimeError("GPU safety margin")
                key=row["sha"]
                src=root/(key+".jpg")
                assert digest(src)==key
                with Image.open(src) as image:
                    hits,=runner.match([image])
                pairs.append((row["objects"],hits))
                outputs[key]=hits
            stats = score(pairs)
            stats.update(frames=len(pairs),empty=sum(not g for g,h in pairs))
            report["countries"][cc]=stats
            Path(label+"-"+cc+".json").write_text(json.dumps(outputs))
            print(label,cc,stats["iou50"],stats["frame"],flush=True)
        Path(label+".tmp").write_text(json.dumps(report,indent=2))
        os.replace(label+".tmp", label+".json")
        del runner
        gc.collect()
        torch.cuda.empty_cache()
    if "v3" in models:
        checks={}
        for label,(_,sha) in BASE.items():
            ref=json.loads(Path(label+".json").read_bytes())
            assert (ref["test"],ref["sha"],ref["policy"])==(pin,sha,report["policy"])
            checks[label]={cc:blockers(ref["countries"][cc],report["countries"][cc]) for cc in COUNTRIES}
        Path("gate.json").write_text(json.dumps(dict(released=False,blockers=checks,
            pending=["independent_ad_and_back_truth","35_class_business_replay","simulation_replay"]),indent=2))


if __name__ == "__main__":
    with open("/data/avsynth/state/clip_flow/.mining.lock","a") as lock, open("/data/render_hybrid/.objtask.lock","a") as render:
        for f in (lock,render):
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1]=="baseline":
            evaluate(BASE)
        elif sys.argv[1]=="candidate":
            evaluate({"v3":("tsr_sign_global_v3.pt",json.loads(Path("trained.json").read_bytes())["sha"])})
        else:
            raise ValueError("unknown mode")
