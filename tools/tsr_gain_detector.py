"""Paired RC10M detection-head pilot. Same backgrounds and frozen production decision rules."""
import os,sys,json,hashlib,random,time,math
from pathlib import Path
os.environ.update(CUBLAS_WORKSPACE_CONFIG=":4096:8",YOLO_AUTOINSTALL="false",YOLO_OFFLINE="true",YOLO_CONFIG_DIR=str(Path.cwd()))
from contextlib import ExitStack
import fcntl
from rc10m_infer import ROOT,ARM,HOME,POLICY,WEIGHT
D=HOME/"data1"
VAL=ROOT/"rc15-20261229"
OUT=Path("detector")
SEED=5017
def digest(data):return hashlib.sha256(data).hexdigest()
def load(f):return json.loads(f.read_bytes())
def lines(f):
    for line in f.open():yield json.loads(line)
def guard():
    locks=ExitStack()
    try:
        for p in ["/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"]:
            f=locks.enter_context(open(p,"r+"))
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BaseException:
        locks.close();raise
    return locks
def get_data():
    import cv2,numpy as np
    valid={}
    for folder in (Path("."),Path("extra")):
        for r,q in zip(lines(folder/"result.jsonl"),lines(folder/"qc.jsonl")):
            if q["accepted"]:
                assert r["output_sha"]==q["output_sha"] and r["sha"]==q["sha"]
                valid[r["sha"]]=r
    assert len(valid)==123
    blocked={r["sha"] for panel in ("hold","auxiliary","site","cal","extended","road") for r in load(VAL/"cache"/panel/"index.json")}
    sources=[r for r in lines(D/"rows.jsonl") if r["kind"]=="full" and r["split"]=="train" and r["sha"] not in blocked and "2M" in r["path"] and "8M" not in r["path"]]
    pairs=[r for r in sources if r["sha"] in valid]
    replay=[r for r in sources if r["country"] in ("AT","CZ") and r["sha"] not in valid]
    rng=random.Random(SEED)
    rng.shuffle(replay)
    chosen=pairs+replay[:3*len(pairs)]
    rng.shuffle(chosen)
    assert len(pairs)>50 and len(chosen)==len(set(r["sha"] for r in chosen))
    records=[]
    for r in chosen:
        p=D/"images/train"/(r["name"]+".jpg")
        f=D/"labels/train"/(r["name"]+".txt")
        assert p.resolve()==p and f.resolve()==f
        assert digest(p.read_bytes())==r["image_sha"] and digest(f.read_bytes())==r["label_sha"]
        labels=np.loadtxt(f,dtype=np.float32).reshape(-1,5)
        w,h=r["size"]
        boxes=labels[:,1:5].copy()
        alt=boxes.copy()
        photo=None
        if r["sha"] in valid:
            x=valid[r["sha"]]
            assert r["image_sha"]==x["sha"] and digest(Path(x["path"]).read_bytes())==x["output_sha"]
            def norm(b):
                l,t,u,v=b
                return np.array([.5*(l+u)/w,.5*(t+v)/h,(u-l)/w,(v-t)/h])
            delta=np.max(abs(boxes-norm(x["src_box"]))*[w,h,w,h],axis=1)
            if not len(delta) or min(delta)>2:continue
            alt[delta.argmin()]=norm(x["box"])
            photo=x["path"]
        records.append(dict(sha=r["sha"],original=str(p),sim=photo,real_box=boxes.tolist(),sim_box=alt.tolist()))
    print("paired sources",sum(bool(x["sim"]) for x in records),"total",len(records),flush=True)
    assert sum(bool(x["sim"]) for x in records)>=50
    return records

def train(arm,records):
    import torch,cv2,numpy as np
    from ultralytics import YOLO
    from ultralytics.cfg import get_cfg
    from types import SimpleNamespace
    random.seed(SEED);np.random.seed(SEED);torch.manual_seed(SEED)
    path=ARM/"fit/fit/weights/best.pt"
    assert digest(path.read_bytes())==WEIGHT
    model=YOLO(str(path)).model.float().cuda().eval()
    assert model.model[-1].nc==1
    model.args=SimpleNamespace(**{**vars(get_cfg()),**dict(model.args)})
    model.requires_grad_(False)
    head=model.model[-1]
    head.train()
    for n,p in head.named_parameters():
        if not n.startswith("dfl."):p.requires_grad_(True)
    for m in head.modules():
        if isinstance(m,torch.nn.BatchNorm2d):m.eval()
    opt=torch.optim.AdamW([p for p in head.parameters() if p.requires_grad],lr=1e-5,weight_decay=.01)
    start=time.monotonic()
    for off in range(0,len(records),2):
        images=[];targets=[]
        for i,r in enumerate(records[off:off+2]):
            p=(r["sim"] if arm=="sim" else None) or r["original"]
            image=cv2.imread(p)
            h,w=image.shape[:2]
            ratio=min(1536/w,768/h); nw,nh=round(w*ratio),round(h*ratio)
            canvas=np.full((768,1536,3),114,np.uint8)
            x,y=(1536-nw)//2,(768-nh)//2
            canvas[y:y+nh,x:x+nw]=cv2.resize(image,(nw,nh))
            images.append(canvas[:,:,::-1].copy())
            for cx,cy,bw,bh in r[arm+"_box"]:
                targets.append([i,0,(cx*nw+x)/1536,(cy*nh+y)/768,bw*nw/1536,bh*nh/768])
        a=torch.tensor(targets,dtype=torch.float32,device="cuda").view(-1,6)
        batch={"img":torch.from_numpy(np.stack(images)).cuda().permute(0,3,1,2).float()/255,
               "batch_idx":a[:,0],"cls":a[:,1:2],"bboxes":a[:,2:]}
        opt.zero_grad(set_to_none=True)
        losses,_=model.loss(batch)
        loss=losses.sum()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(head.parameters(),10,error_if_nonfinite=True)
        opt.step()
        if off%80==0:print(arm,off,round(float(loss),4),round(time.monotonic()-start,1),flush=True)
    torch.save(head.state_dict(),OUT/(arm+".pt"))
    print("trained",arm,round(time.monotonic()-start,2),flush=True)

def evaluate(arm,split="hold"):
    import cv2,numpy as np,torch
    sys.path[:0]=[str(ROOT/p) for p in ("rc10_1228/src","tsr-recovery-rc8-20261227/pkg01","tsr-single-rc9-20261227/src","v4-rc5-20261227","v4-rc3-20261226/rc4","v4-rc3-20261226","tsr-first-stage-20261227","v3-ro-20261226")]
    from tsr_rc8_forward import views,FLOOR,infer
    from tsr_rc8_eval import attach,select
    from tsr_rc8_features import encoder
    from tsr_rc8_face import checked_heads
    from rc10_frame_gpu import multiview
    from ultralytics import YOLO
    import rc10m_countries as cc
    params=load(ARM/"policy/policy.json")
    assert digest((ARM/"policy/policy.json").read_bytes())==POLICY and digest((ARM/"fit/fit/weights/best.pt").read_bytes())==WEIGHT
    heads=checked_heads(HOME/"heads1",params["face"])
    params=dict(params["choice"]["params"],cut=.001)
    enc=encoder("cuda")
    net=YOLO(str(ARM/"fit/fit/weights/best.pt"))
    net.model.model[-1].load_state_dict(torch.load(OUT/(arm+".pt"),map_location="cpu",weights_only=True))
    rules=json.loads(Path("/opt/ue5_synth/dashboard/static/tsr-loop/countries.json").read_bytes())
    rows=load(VAL/"locked"/(split+".json"))
    result={}
    for off in range(0,len(rows),6):
        batch=rows[off:off+6]
        images=[]
        for r in batch:
            raw=Path(r["path"]).read_bytes()
            assert digest(raw)==r["sha"]
            images.append(cv2.imdecode(np.frombuffer(raw,np.uint8),1))
        preds=multiview(net,images,views,FLOOR)
        for im,pred,r in zip(images,preds,batch):
            cut=rules["thresholds"].get(r["country"],rules["generic"])
            def choose(v):
                v.update(single_front=True,sha=r["sha"])
                return select(attach([(im,v)],enc,heads)[0]["hits"],params,WEIGHT)
            hits=choose(pred)
            if any(abs(h["score"]-cut)<.003 for h in hits):
                hits=choose(infer(net,im,1536,0,"tiles"))
            result[r["sha"]]=[[list(map(int,h["box"])),float(h["score"])] for h in hits if cut<=h["score"]<=1]
        if off%60==0:print(arm,off,len(rows),flush=True)
    assert len(result)=={"hold":400,"auxiliary":600}[split]
    (OUT/((split+"-" if split!="hold" else "")+arm+".json")).write_text(json.dumps(result))

if __name__=="__main__":
    import torch,cv2
    torch.set_num_threads(2);cv2.setNumThreads(1)
    with guard():
        assert torch.cuda.mem_get_info()[0]>6*2**30
        torch.cuda.set_per_process_memory_fraction(.48)
        if sys.argv[1]=="train":
            OUT.mkdir(exist_ok=True)
            records=get_data()
            (OUT/"pairs.json").write_text(json.dumps(records))
            for arm in ("real","sim"):
                train(arm,records);torch.cuda.empty_cache()
        else:
            with torch.inference_mode():evaluate(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else "hold")
