import os, json, time, sys
from pathlib import Path
tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from PIL import Image, ImageDraw
import cv2, numpy as np
from tsr_native_predict import MODELS
from tsr_country import digest
from tsr_mining import candidates,iou
from tsr_rc3_local import local_root


def entries(root):
    pool=root/"pool-1"
    split=json.loads((root/"split.json").read_bytes())
    for path in sorted(pool.glob("*/sources.jsonl")):
        for r in map(json.loads,path.read_bytes().splitlines()):
            yield r,split[r["sha"]],path.parent/(str(r["index"])+".jpg")


def hits(root,key,code):
    d=json.loads((root/("pool-1-"+code)/(key+".json")).read_bytes())
    if d["sha"]!=key or d["weight"]!=MODELS[code] or d["size"]!=1152:
        raise ValueError("prediction provenance")
    return candidates(d["boxes"],.05)


def chips(root):
    crops=[]
    meta=[]
    for r,role,path in entries(root):
        if role=="test":
            continue
        if r["country"]=="RO" or digest(path)!=r["sha"]:
            raise ValueError("invalid training source")
        im=Image.open(path)
        for hit in hits(root,r["sha"],"rc4"):
            x,y,u,v=hit["box"]
            w,h=u-x,v-y
            chip=im.crop((x-w*.32,y-h*.32,u+w*.32,v+h*.32))
            crops.append(chip.resize((92,92)))
            meta.append(dict(key=r["sha"],box=hit["box"],split=role))
        im.close()
    for k in range(0,len(meta),120):
        im=Image.new("RGB",(960,112*((min(120,len(meta)-k)+9)//10)))
        d=ImageDraw.Draw(im)
        for n,chip in enumerate(crops[k:k+120]):
            x,y=n%10*96,n//10*112
            d.text((x,y),str(k+n),fill="white")
            im.paste(chip,(x,y+16))
        im.save(root/("chips%d.jpg"%k),quality=93)
    (root/"chips.json").write_text(json.dumps(meta))
    print(len(meta))


def encode(root):
    from tsr_v4_faces import Encoder,crop
    from tsr_v4_train import DINO
    import torch
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    net=Encoder(DINO,"cpu")
    dest=root/"vectors"
    dest.mkdir(exist_ok=True)
    for code in MODELS:
        for r,role,path in entries(root):
            key=r["sha"]
            f=dest/(key+code+".npy")
            if f.exists() or (role!="test" and code=="rc5"):
                continue
            for _ in range(600):
                if (root/("pool-1-"+code)/(key+".json")).exists():
                    break
                time.sleep(2)
            if digest(path)!=key:
                raise ValueError("image drift")
            im=cv2.imread(str(path))
            boxes=hits(root,key,code)
            np.save(f,net.encode([crop(im,h["box"]) for h in boxes]))
        print(code,"encoded")


if __name__=="__main__":
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise ValueError("CPU only")
    root=local_root(Path.cwd())
    chips(root)
    encode(root)
