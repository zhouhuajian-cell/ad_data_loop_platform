"""Single-card candidate stress. Run with the Hub idle; never load another SigLIP on CUDA."""
import argparse
import fcntl
import json
from contextlib import ExitStack
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_country import COUNTRIES, Release, FineHeads, digest
from tsr_mining import candidates
from tsr_acceptance import score, fine_score


def memory():
    query=["nvidia-smi","-i","0","--query-gpu=memory.free,memory.total","--format=csv,noheader,nounits"]
    return list(map(int,subprocess.check_output(query,text=True,timeout=5).strip().split(",")))


def run(root, manifest, panel, output):
    import torch
    import cv2
    import perception_engine as engine
    import scene_adapter
    from PIL import Image
    from train_per_country_heads import map_xml_object_to_class
    release=Release(manifest,manifest.parent.name,evaluation=True)
    cfg=json.loads(panel.read_bytes())
    if digest(cfg["registry"])!=cfg["pin"] or engine.core.service_endpoint():
        raise ValueError("Unexpected Hub or worker configuration")
    spec=json.loads(Path(cfg["registry"]).read_bytes())["profiles"]["production"]
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
    output.mkdir(exist_ok=False,parents=True)
    with ExitStack() as stack:
        for path in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
            lock=stack.enter_context(open(path,"a"))
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        available,total=memory()
        if available<3000:
            raise RuntimeError("Not enough memory for a bounded GPU test")
        torch.cuda.set_per_process_memory_fraction(1050/total,0)
        hub=stack.enter_context(scene_adapter._client_process(spec,"production",cfg["pin"]))
        miner=engine.traffic_sign_miner(dict(expand=False,confidence=.35))
        miner.release=release
        miner.fine=FineHeads(release,hub.vectors)
        if digest(engine.core.SIGN_MODEL)!=release.data["detectors"]["active"]["sha256"]:
            raise ValueError("Baseline changed")
        report={}
        count=0
        started=time.monotonic()
        seen=set()
        splits=[cc+"_test" for cc in COUNTRIES]
        if (root/"TH_reserve/selected.json").is_file():
            splits.append("TH_reserve")
        for split in splits:
            cc=split[:2]
            folder=root/split
            rows=json.loads((folder/"selected.json").read_bytes())
            truth,old,new={},{},{}
            for row in rows:
                available=min(available,memory()[0])
                if available<1700:
                    raise RuntimeError("GPU safety reserve reached")
                key=row["sha"]
                path=folder/(key+".jpg")
                if key in seen or digest(path)!=key:
                    raise ValueError("Duplicate or changed frame")
                seen.add(key)
                image=Image.open(path).convert("RGB")
                old[key]=candidates(miner.predict(miner.primary,[image],960,.25)[0],.35)
                new[key]=miner.match_sources([image],[str(Path(cc)/path.name)])[0]
                if miner.primary.predictor.device.type!="cuda":
                    raise RuntimeError("Expected a GPU detector")
                truth[key]=[dict(o,code=map_xml_object_to_class(o["attrs"])) for o in row["objects"]]
                count+=1
            if not truth:
                raise ValueError("No samples for "+cc)
            after=[(truth[k],new[k]) for k in truth]
            report[split]=dict(before=score([(truth[k],old[k]) for k in truth]),after=score(after),
                            fine=fine_score(after),count=len(rows))
            dest=output/split
            dest.mkdir()
            (dest/"final-inference.json").write_text(json.dumps(new))
            (dest/"baseline.json").write_text(json.dumps(old))
        result=dict(release=release.pin,countries=report,frames=count,min_free_mib=available,
                    reserved_mib=torch.cuda.max_memory_reserved()/1048576,seconds=time.monotonic()-started)
        (output/"final-report.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("root","manifest","panel","output"):
        parser.add_argument(key,type=Path)
    run(**vars(parser.parse_args()))
