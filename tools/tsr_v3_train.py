"""Equal-budget matched three-arm experiment. Fine-tune one SignNet component, never update production."""
import os
os.environ["CUBLAS_WORKSPACE_CONFIG"]=":4096:8"
import numpy as np, torch, torch.nn.functional as F, sys, random
from tsr_gain_render import S,ROOT,digest,read,Path,cv2,json,Counter,defaultdict,locked
sys.path.insert(0,str(S/"sign/code"))
from rc12_signnet import net,crop,normalize
SEEDS=[4201,4202,4203]
STEPS=384
BS=192
K=4
BASE=S/"sign/run/final.pt"
PIN="74460bfa62b33b0f571658751c90ae34253fc8813f7cfc713fb2a6fcdbe9a840"
def rng(seed):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)

def data():
    root=Path.cwd()
    v2=root.parent/"tsr-gain-20261230"
    def rows(file):
        return list(map(json.loads,file.read_text().splitlines()))
    old=rows(root/"v2.jsonl")
    new=rows(root/"rim/result.jsonl")
    oq=rows(v2/"qc.jsonl")+rows(v2/"extra/qc.jsonl")
    nq=rows(root/"rim/qc.jsonl")
    oscore=rows(root/"v2sem.jsonl")
    nscore=rows(root/"rim/sem.jsonl")
    valid=[]
    for a,b,c,d,e,f in zip(old,new,oq,nq,oscore,nscore):
        assert a["sha"]==b["sha"]==c["sha"]==d["sha"]==e["sha"]==f["sha"]
        assert a["code"]==b["code"] and a["box"]==b["box"]
        if not (c["accepted"] and d["accepted"] and e["decision"]==f["decision"]=="support"):continue
        images=[]
        for r,q,sem in ((a,c,e),(b,d,f)):
            raw=Path(r["path"]).read_bytes()
            assert digest(raw)==r["output_sha"]==q["output_sha"]==sem["output_sha"]
            assert q["qc3_class_id"]==(0 if r["code"]=="max_speed" else 1)
            images.append(crop(cv2.imdecode(np.frombuffer(raw,np.uint8),1),r["box"]))
        valid.append((b,np.stack(images)))
    assert len(valid)==len(set(x["sha"] for x,_ in valid))==43
    return valid

def train(study=None):
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.backends.cudnn.benchmark=False
    torch.backends.cudnn.deterministic=True
    assert digest(BASE.read_bytes())==PIN
    state=torch.load(BASE,map_location="cpu",weights_only=True)
    codes=state["codes"];speeds=state["speeds"]
    assert len(codes)==36
    cache=S/"sign/cache"
    assert read(cache/"ready.json")["inputs"]["train"]["boxes"]==digest((cache/"train.json").read_bytes())
    tr=read(cache/"train.json")
    arr=np.load(cache/"train.npy",mmap_mode="c" if study else "r")
    assert len(arr)==len(tr)==196792
    trainsha={x["sha"] for x in tr}
    sets=[{x["sha"] for x in read(ROOT/"locked"/(s+".json"))} for s in ("hold","auxiliary")]
    assert not (sets[0]&sets[1]) and all(not x&trainsha for x in sets)
    if study:study.corrected(arr,tr)
    valid=study.data() if study else data()
    assert all(x["sha"] in trainsha for x,_ in valid)
    imgs=np.stack([im for _,im in valid])
    def label(r):
        return (codes.index(r["code"]),speeds.index(r["number"]) if r["code"]=="max_speed" and r["number"] in speeds else -100)
    y=np.array([label(x) for x in tr])
    sy=np.array([label(x) for x,_ in valid])
    pools=defaultdict(list)
    for i,(a,b) in enumerate(y.tolist()):
        pools[a,b].append(i)
    assert all(tuple(t) in pools for t in sy)
    counts=Counter(y[:,0])
    weights=np.array([counts[c]**-.5 for c in y[:,0]])
    weights=(weights/weights.mean()).clip(.3,5)
    arms=getattr(study,"arms",("real","v32") if study else ("real","v2","v3"))
    policy=dict(arms=arms,start=PIN,simulation=len(valid),seeds=SEEDS,steps=STEPS,batch=BS,synthetic_per_batch=K,
        lr=0.0001,weight_decay=.01,sample_sha=digest(json.dumps([x["output_sha"] for x,_ in valid]).encode()),
        codes=Counter(x["code"] for x,_ in valid),real_images=len(trainsha),test_overlap=0)
    print(policy,flush=True)
    out=Path("mixed" if study else "paired");out.mkdir()
    (out/"policy.json").write_text(json.dumps(policy,indent=2))
    for seed in SEEDS:
        gen=np.random.default_rng(seed)
        base=gen.choice(len(tr),(STEPS,BS-K),p=weights/weights.sum())
        simulated=np.concatenate([gen.permutation(len(valid)) for _ in range(STEPS*K//len(valid)+1)])[:STEPS*K].reshape(STEPS,K)
        refs=np.array([[gen.choice(pools[tuple(sy[j])]) for j in batch] for batch in simulated])
        assert np.array_equal(y[refs],sy[simulated])
        for arm in arms:
            with locked():
                assert torch.cuda.mem_get_info()[0]>5*2**30
                torch.cuda.set_per_process_memory_fraction(.4)
                rng(seed)
                model=net(len(codes),len(speeds))
                model.load_state_dict(state["weights"])
                model.cuda().to(memory_format=torch.channels_last).train()
                opt=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=.01)
                scheduler=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=STEPS,eta_min=1e-5)
                for batch,control,addon in zip(base,refs,simulated):
                    labels=torch.from_numpy(np.concatenate([y[batch],y[control]])).cuda()
                    extra=arr[control] if arm=="real" else imgs[addon] if len(arms)==2 else imgs[addon,arms.index(arm)-1]
                    x=normalize(torch.from_numpy(np.concatenate([arr[batch],extra])).cuda())
                    x=x*(.78+.44*torch.rand(BS,1,1,1,device="cuda"))+(torch.rand(BS,1,1,1,device="cuda")-.5)*.38
                    if random.random()<.3:x=F.avg_pool2d(x,3,1,1)
                    if random.random()<.3:x=torch.roll(x,(random.randint(-2,2),random.randint(-2,2)),dims=(2,3))
                    opt.zero_grad(set_to_none=True)
                    z=model(x)
                    loss=F.cross_entropy(z[:,:36],labels[:,0],label_smoothing=.03)
                    loss+=.55*F.cross_entropy(z[:,36:],labels[:,1],reduction="sum")/(labels[:,1]!=-100).sum().clamp_min(1)
                    loss.backward()
                    torch.nn.utils.clip_grad_norm_(model.parameters(),5,error_if_nonfinite=True)
                    opt.step();scheduler.step()
                torch.save(dict(weights=model.state_dict(),seed=seed,arm=arm,research_only=True),out/(str(seed)+"-"+arm+".pt"))
                print("finished",seed,arm,"steps",STEPS,"peak_MiB",torch.cuda.max_memory_allocated()>>20,flush=True)
                del model,opt,scheduler,z,loss,x,labels
                torch.cuda.empty_cache()
if __name__=="__main__":train()
