"""Repeat the fixed 830-triangle internal audit without changing any threshold."""
from pathlib import Path
from collections import Counter
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import cv2
import torch
from PIL import Image
import perception_engine
from tsr_country import Release,checked,digest
from tsr_v4 import Signs,select
from tsr_v4_train import read
from tsr_acceptance import score
from tsr_v4_report import localization


def run(v,root):
    if torch.cuda.is_available():
        raise RuntimeError("use CPU diagnostic worker")
    torch.set_num_threads(3)
    cv2.setNumThreads(1)
    manifest=Path((root/"candidate.txt").read_text())
    bundle=Release(manifest,manifest.parent.name,evaluation=True)
    weight=checked(bundle.root,bundle.data["detectors"]["v4"])
    detector=Signs.from_release(bundle,perception_engine.detector(weight))
    selected=read(v/"sources.json")["selected"]
    samples=read(v/"refine/triangle-final/triangle-v3.json")
    assert sum(len(gt) for key,gt,h in samples)==830
    result={k:[] for k in ("v3","verified","v4")}
    for i,(key,gt,baseline) in enumerate(samples):
        assert selected[key]["split"]=="val"
        path=v/"raw"/selected[key]["path"]
        assert digest(path)==key
        with Image.open(path) as image:
            hits=detector.match([image])[0]
        result["v3"].append((gt,baseline))
        result["verified"].append((gt,[dict(h,box=h["detector_box"]) for h in hits]))
        result["v4"].append((gt,hits))
        if i%100==0:
            print(i,flush=True)
    # Only triangles are annotated here, so never report precision.
    info={k:{l:m["tp"] for l,m in score(rows).items() if l in ("iou50","iou75","iou85")}
          for k,rows in result.items()}
    info.update(targets=830,common=localization(result),release=bundle.pin)
    (root/"triangles.json").write_text(json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    run(Path(sys.argv[1]),Path.cwd())
