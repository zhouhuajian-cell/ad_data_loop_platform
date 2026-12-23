"""Offline gradient/restore checks only. Synthetic inputs never enter evaluation."""
import gc
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import incremental_models as models


def exercise(family,phrase):
    torch.manual_seed(7)
    profile=dict(family=family,phrase=phrase,prompts=["forklift","car"],
                 threshold=.25,nms=.5,size=224)
    model=models.create(profile,"cpu")
    original=model.snapshot()
    optimizer=torch.optim.AdamW(model.parameters().values(),lr=1e-5,weight_decay=0)
    image=Image.fromarray(np.random.default_rng(7).integers(0,255,(224,224,3),dtype=np.uint8))
    example,yes,no=(torch.randn(8,79),1,0) if family=="temporal" else (image,[[.25,.25,.66,.61]],[])
    reference=models.predict(model,example,profile)
    results=[model.step(example,y,optimizer) for y in (yes,no)]
    changed=sum(not torch.equal(original[k],v) for k,v in model.parameters().items())
    assert changed>0 and all(n>0 for _,n in results)
    model.restore(original)
    assert models.predict(model,example,profile)==reference
    print(family,"changed",changed,"of",len(original),"restored",flush=True)


if __name__=="__main__":
    if os.getenv("CUDA_VISIBLE_DEVICES")!="-1" or os.getenv("PERCEPTION_SOCKET"):
        raise RuntimeError("requires an isolated CPU test process")
    torch.set_num_threads(2)
    for name,phrase in (("tsr","speed_limit"),("yolo","car"),("world","forklift"),
                        ("grounding_dino","traffic sign"),("dinov2","traffic sign"),
                        ("temporal","crossing")):
        exercise(name,phrase)
        gc.collect()
