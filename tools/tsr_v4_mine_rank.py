"""Rank for visual inspection, not ground truth. Only local weights and training imagery."""
from pathlib import Path
import sys,json
import torch
import numpy as np
from PIL import Image
from transformers import SiglipModel,SiglipProcessor
from tsr_training_guard import training_lease
from tsr_v3_mine import free

GROUPS=[
    ['a roadside billboard displaying a commercial advertisement','a company logo, storefront or commercial business sign','a large advertising board with pictures and text'],
    ['the gray metal back side of a traffic sign on a post','the rear of a road sign with a vertical pole and metal rails','a blank grey metal plate seen from behind'],
    ['an electronic LED road sign with illuminated digits at night','a black variable message highway sign with glowing red lights at night','a bright digital speed limit sign'],
    ['the front of an official road traffic sign','a speed limit or regulatory sign with symbols','a directional traffic sign with arrows'],
    ['a building window or road furniture','a vehicle headlight or mirror','a shadow or a tree']
]


def run(local,road=None):
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(.42)
    proc=SiglipProcessor.from_pretrained(local,local_files_only=True)
    model=SiglipModel.from_pretrained(local,torch_dtype=torch.float16,local_files_only=True).eval().cuda()
    text=proc(text=sum(GROUPS,[]),padding="max_length",return_tensors="pt").to("cuda")
    unit=lambda z:torch.nn.functional.normalize(z.float(),dim=-1)
    if road:
        rows=[json.loads(l) for l in open(Path(road)/"proposals.jsonl")]
        # Restrict to meaningful resolutions and keep date splits, even during ranking.
        keep=[]
        for r in rows:
            x,y,u,b=r["box"]
            if min(u-x,b-y)>=22 and y>=25 and (r["det"]>=.13 or min(u-x,b-y)>=38 or r["light"]<70):
                keep.append(r["id"])
    else:
        rows=[json.loads(l) for l in open("real-candidates.jsonl")]
        keep=[]
        for r in rows:
            x,y,u,b=r['box']
            if min(u-x,b-y)>=20 and (r['origin']=='unmatched' or r['night'] or r['dark']>.55):
                keep.append(r['id'])
    from tsr_rc3_local import local_root
    output=local_root(Path(road or "."))
    with torch.inference_mode():
        keys=unit(model.get_text_features(**text))
        scores=[]
        for i in range(0,len(keep),8):
            if i%400==0:
                print(i,len(keep),free(),flush=True)
                if free()<2600:
                    raise RuntimeError("GPU reserve")
            images=[]
            for idx in keep[i:i+8]:
                with Image.open((road+"/tiles/" if road else "regions/")+str(idx)+".jpg") as f:
                    images.append(f.convert("RGB"))
            pixels=proc(images=images,return_tensors="pt").pixel_values.to("cuda",dtype=torch.float16)
            logits=(unit(model.get_image_features(pixel_values=pixels))@keys.T).reshape(len(images),len(GROUPS),3)
            scores.extend(logits.mean(-1).cpu().tolist())
            if i%400==0:
                (output/"rank.tmp").write_text(json.dumps(list(zip(keep,scores))))
                (output/"rank.tmp").replace(output/"rank-progress.json")
    if not np.isfinite(scores).all():
        raise ValueError("invalid SigLIP evidence")
    (output/"ranking.json").write_text(json.dumps(list(zip(keep,scores))))


if __name__=="__main__":
    from tsr_rc3_local import local_root
    local_root(Path.cwd())
    with training_lease():
        run(sys.argv[1],"TH" if "--thai" in sys.argv else "BR" if "--road" in sys.argv else None)
