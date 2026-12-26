"""Extract original and training-only augmented crop features for the CN/BR residual."""
import argparse
import fcntl
import json
from contextlib import ExitStack
from pathlib import Path
import random
from types import SimpleNamespace

import numpy as np
from PIL import Image,ImageEnhance,ImageFilter
import torch

import scene_adapter
from tsr_country import FineHeads,digest


def samples(root,cc,template):
    rng=random.Random(203)
    icon=Image.open(template).convert("RGBA") if cc=="BR" else None
    epochs={}
    for phase in ("train","test"):
        directory=root/(cc+"_"+phase)
        for row in json.loads((directory/"selected.json").read_bytes()):
            key=row["sha"]
            path=directory/(key+".jpg")
            if digest(path)!=key or epochs.setdefault(key,phase)!=phase:
                raise ValueError("changed source or split overlap")
            image=Image.open(path).convert("RGB")
            for obj in row["objects"]:
                x,y,u,v=obj["box"]
                size=int(min(u-x,v-y))
                if size<18:
                    continue
                label=obj["code"]
                pad=max(u-x,v-y)*.14
                crop=image.crop((max(0,int(x-pad)),max(0,int(y-pad)),
                                 min(image.width,int(u+pad)),min(image.height,int(v+pad))))
                # Preserve the existing diagonal subtype in the parent model.
                # New training examples target the previously unsupported bar variant.
                if not (phase=="train" and cc=="BR" and label=="Ban_NoEntry"):
                    yield crop,[phase,label,key,obj["box"]]
                if cc=="BR" and phase=="train" and label=="max_speed" and size>=22:
                    face=icon.resize((size,size)).rotate(rng.uniform(-8,8),resample=Image.Resampling.BICUBIC)
                    face=ImageEnhance.Brightness(face).enhance(rng.uniform(.45,1.05))
                    patch=crop.copy()
                    patch.paste(face,((crop.width-size)//2,(crop.height-size)//2),face.getchannel("A"))
                    yield patch.filter(ImageFilter.GaussianBlur(rng.uniform(.2,1.2))),["synthetic","Ban_NoEntry",key,obj["box"]]


def prepare(root,manifest,panel,template,output):
    if torch.cuda.is_available():
        raise RuntimeError("Use a CPU client and the pinned Hub")
    if digest(manifest)!=manifest.parent.name:
        raise ValueError("snapshot changed")
    data=json.loads(manifest.read_bytes())
    for path,sha in data["backbone_hashes"].items():
        if digest(path)!=sha:
            raise ValueError("encoder changed")
    cfg=json.loads(panel.read_bytes())
    if digest(cfg["registry"])!=cfg["pin"]:
        raise ValueError("Hub changed")
    spec=json.loads(Path(cfg["registry"]).read_bytes())["profiles"]["production"]
    output.mkdir(exist_ok=False,parents=True)
    with scene_adapter._client_process(spec,"production",cfg["pin"]) as adapter:
        def vectors(images):
            with ExitStack() as stack:
                for name in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
                    lease=stack.enter_context(open(name,"a"))
                    fcntl.flock(lease,fcntl.LOCK_EX)
                return adapter.vectors(images)
        features=FineHeads(SimpleNamespace(data=data),vectors)
        for cc in ("CN","BR"):
            values,meta,batch=[],[],[]
            with torch.inference_mode():
                for image,item in samples(root,cc,template):
                    batch.append(image)
                    meta.append(item)
                    if len(batch)==2:
                        values.extend(features.features(batch).numpy())
                        batch.clear()
                if batch:
                    values.extend(features.features(batch).numpy())
            np.save(output/(cc+".npy"),np.stack(values))
            (output/(cc+".json")).write_text(json.dumps(meta))
    (output/"sources.json").write_text(json.dumps(dict(encoder=manifest.parent.name,
                                              template=digest(template),hub=cfg["pin"])))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("root","manifest","panel","template","output"):
        parser.add_argument(name,type=Path)
    torch.set_num_threads(4)
    prepare(**vars(parser.parse_args()))
