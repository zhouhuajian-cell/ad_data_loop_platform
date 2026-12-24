"""Isolated Qwen2-VL ablations. No labels, online inference or production writes."""
import argparse
import json
import os
from pathlib import Path
import torch
from safetensors import safe_open

from scene_mining import SceneIndex
from scene_review import keyframes, marked_frame
from perception_pose import MultiFrameJudge


class FullHead(torch.nn.Module):
    def __init__(self,root):
        super().__init__()
        files=json.loads((root/"model.safetensors.index.json").read_bytes())["weight_map"]
        with safe_open(str(root/files["lm_head.weight"]),framework="pt",device="cpu") as f:
            self.weight=f.get_tensor("lm_head.weight").float()

    def forward(self,x):
        return torch.nn.functional.linear(x[:,-1:].cpu().float(),self.weight).to(x.device)


def probe(judge,images,prompt,caption=False):
    proc=judge.processor
    content=[{"type":"image"} for _ in images]+[{"type":"text","text":prompt}]
    text=proc.apply_chat_template([dict(role="user",content=content)],tokenize=False,add_generation_prompt=True)
    batch=proc(text=[text],images=images,return_tensors="pt").to("cuda")
    with torch.inference_mode():
        if caption:
            result=judge.model.generate(**batch,do_sample=False,max_new_tokens=28)
            return proc.tokenizer.decode(result[0,batch.input_ids.size(1):],skip_special_tokens=True)
        logits=judge.model(**batch,use_cache=False).logits[0,-1].float()
        if not torch.isfinite(logits).all():
            raise ValueError("nonfinite logits")
        ids=[proc.tokenizer.encode(word,add_special_tokens=False) for word in ("A","B","C","Yes","No")]
        if any(len(i)!=1 for i in ids):
            raise ValueError(str(ids))
        return dict(top=proc.tokenizer.decode(logits.argmax().view(1)),
                    abc=logits[[i[0] for i in ids[:3]]].softmax(0).tolist(),
                    semantic=logits[[i[0] for i in ids[3:]]].softmax(0).tolist())


def run(root,source,mode,indices):
    import bitsandbytes as bnb
    judge=MultiFrameJudge(root,precision="fp16" if mode in ("baseline","input") else "bf16",
                          keep_visual=mode=="visual")
    judge.model.lm_head=FullHead(root)
    tower=judge.model.visual
    if mode in ("input","bfinput"):
        tower.get_dtype=lambda:tower.patch_embed.proj.weight.dtype
    print(json.dumps(dict(mode=mode,vision_nf4=sum(isinstance(m,bnb.nn.Linear4bit) for m in tower.modules()),
                          dtype=str(tower.get_dtype()),bf16_supported=torch.cuda.is_bf16_supported())),flush=True)
    index=SceneIndex(source/"external2.sqlite")
    events=[e for name in ("truck_front","pedestrians","two_wheels")
            for e in json.loads((source/("release-"+name+".json")).read_bytes())["events"]]
    for i in indices:
        e=events[i]
        rec=index.get(e["uid"])
        if e["evidence_revision"]!=rec["revision"]:
            raise ValueError("stale evidence")
        frames=keyframes(e)
        views=[marked_frame(rec["frames"][j],e["marks"].get(str(j),[]),j==e["keyframe"]) for j in frames]
        q=("These chronological dashcam images show the trigger interval. "
           "Use numbered boxes to locate the same targets across frames. "
           "Question: "+e["description"].rstrip("?")+"? A clear appearance in any trigger frame "
           "is sufficient for presence. For motion or interaction, require temporal evidence. "
           "Partial occlusion alone does not mean no. ")
        row=dict(i=i,uid=e["uid"],frames=frames)
        for label,options in (("abc","A = yes, B = no, C = uncertain. Respond with one letter only."),
                              ("semantic","Respond with one word only: Yes or No."),
                              ("reverse","Respond with one word only: No or Yes.")):
            row[label]=probe(judge,views,q+options)
        row["caption"]=probe(judge,views,"In one short sentence describe what is inside the yellow boxes in these dashcam frames.",True)
        print(json.dumps(row),flush=True)


if __name__=="__main__":
    import fcntl
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("model",type=Path)
    parser.add_argument("mode",choices=("baseline","bf16","visual","input","bfinput"))
    parser.add_argument("--indices",type=int,nargs="+",default=[3,6,9,13,17])
    args=parser.parse_args()
    with open("/data/render_hybrid/.objtask.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        torch.cuda.set_per_process_memory_fraction(.49)
        run(args.model,args.source,args.mode,args.indices)

