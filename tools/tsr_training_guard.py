"""Reproducible splits and a non-preemptive training lease for the single GPU."""
from pathlib import Path
import hashlib
import json
import uuid


def source_group(path):
    return str(Path(path).resolve().parent)


def grouped(items, key, fraction=.2):
    groups=sorted({source_group(key(x)) for x in items},
                  key=lambda s:hashlib.sha256(s.encode()).digest())
    if len(groups)<2:
        raise ValueError("需要两个独立采集目录才能拆分训练和验证")
    hold=set(groups[:max(1,round(len(groups)*fraction))])
    return ([x for x in items if source_group(key(x)) not in hold],
            [x for x in items if source_group(key(x)) in hold])


def provenance(out,splits):
    records=[]
    assigned={}
    for split,sources in splits.items():
        for path in sorted(set(map(str,sources))):
            sha=hashlib.sha256(Path(path).read_bytes()).hexdigest()
            group=source_group(path)
            for value in (sha,group):
                if assigned.setdefault(value,split)!=split:
                    raise ValueError("跨集合源图或采集组重复 "+path)
            records.append(dict(path=path,group=group,sha=sha,split=split))
    out.mkdir(parents=True,exist_ok=True)
    with (out/"sources.json").open("x",encoding="utf8") as f:
        json.dump(records,f,ensure_ascii=False)


def run_dir(parent):
    out=Path(parent)/"runs"/uuid.uuid4().hex
    out.mkdir(parents=True,exist_ok=False)
    return out


def training_lease():
    import fcntl
    from contextlib import ExitStack
    import torch
    stack=ExitStack()
    if not torch.cuda.is_available():
        return stack
    try:
        for path in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
            f=stack.enter_context(open(path,"a"))
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        free,total=torch.cuda.mem_get_info()
        cap=min(.78,(free-1536*1024**2)/total)
        if cap<.60:
            raise RuntimeError("训练显存余量不足，保持原任务，稍后重试")
        torch.cuda.set_per_process_memory_fraction(cap)
        return stack
    except BaseException:
        stack.close()
        raise
