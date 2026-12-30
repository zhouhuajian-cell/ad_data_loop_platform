"""Fixed-RC10M paired semantic regression, 34 business labels and abstention retained."""
from tsr_v3_train import BASE,PIN,SEEDS,ROOT,S,Path,read,digest,torch,F,net,normalize,locked,json,np,sys,Counter,defaultdict
from tsr_sem_rc16 import RC16SemanticEngine,_wire_paths
_wire_paths()
from rc15_accept import datasets,CODES,BIZ,recognize,update,summarize
from rc16_rare import refine
from rc16_abstain import bank,decide

OUT="mixed" if "--v32" in sys.argv else "paired"

def embeddings(engine,x):
    a=torch.from_numpy(x.copy()).cuda().float().flip(3)/255
    a=F.interpolate(((a-engine._dino_mean)/engine._dino_std).permute(0,3,1,2),
                    size=(224,224),mode="bicubic",align_corners=False)
    with torch.autocast("cuda",dtype=torch.float16):
        y=engine._dino_s(pixel_values=a).last_hidden_state.float()
    feat=F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1)
    score=engine._probe_head(F.normalize(feat-engine._probe_mean,dim=1)*16.).softmax(1)
    return score.cpu().numpy(),(feat.cpu().numpy()@bank().T).max(1)

def eval_panel(split,engine,models):
    panel=list(datasets(split))
    arr=np.load(ROOT/"cache"/split/"crop.npy",mmap_mode="r")
    chunks=[]
    off=0
    aligned=[]
    for row,truth,sc in panel:
        idx={tuple(b):j for j,b in enumerate(row["boxes"])}
        ids=[idx[tuple(b)] for b,q in row["M"]]
        chunks.extend([off+j for j in ids])
        aligned.append((row,truth,{k:v[ids] for k,v in sc.items()}))
        off+=len(idx)
    assert off==len(arr)
    crops=arr[chunks]
    v=[embeddings(engine,crops[i:i+64]) for i in range(0,len(crops),64)]
    probe,sim=[np.concatenate(items) for items in zip(*v)]
    scores={}
    for name,model in models.items():
        scores[name]=np.concatenate([model(normalize(torch.from_numpy(crops[i:i+128].copy()).cuda()))[:,:36].softmax(1).cpu().numpy()
                                     for i in range(0,len(crops),128)])
    primary=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))))
    saved=defaultdict(list)
    at=0
    for row,t,sc in aligned:
        det=row["M"];boxes=[b for b,q in det]
        n=len(boxes)
        span=slice(at,at+n)
        sc["probe"]=probe[span]
        for arm,output in scores.items():
            sc["base"]=output[span]
            style=np.zeros((n,36),dtype="f")
            raw=recognize(sc,boxes,"fusion-guard")
            refined=refine(dict(country=row["country"],boxes=boxes),sc,style,raw,crops[span])
            labels=[decide(label,CODES,sc,i,sim[at+i],style=style[i])[0] for i,label in enumerate(refined)]
            single=[CODES[int(a.argmax())] for a in output[span]]
            for family,pred in [("rc16",labels),("signnet",single)]:
                key=family+"-"+arm
                per=defaultdict(lambda:defaultdict(Counter))
                update(t,det,dict(zip(map(tuple,boxes),pred)),per,Counter())
                for size,groups in per.items():
                    for code,counts in groups.items():
                        primary[key][t["country"]][size][code].update(counts)
                def metric(group):
                    return [sum(per["combined"][code][item] for code in group)
                            for item in ("tp_pred","pred","tp_gt","gt")]
                saved[key].append(metric(BIZ))
        at+=n
    assert at==len(crops)
    tables={k:summarize(v) for k,v in primary.items()}
    assert len({str(v["all"]["combined"]["DETECT"]) for v in tables.values()})==1
    Path(OUT+"/"+split+".json").write_text(json.dumps(tables))
    np.savez(OUT+"/"+split+".npz",**{k:np.array(v) for k,v in saved.items()})
    print(split,len(panel),len(crops),flush=True)
    for k,v in tables.items():
        m=v["all"]["combined"]["BUSINESS"]
        print(k,m,round(100*m["tp_pred"]/m["pred"],3),round(100*m["tp_gt"]/m["gt"],3),flush=True)

if __name__=="__main__":
    assert digest(BASE.read_bytes())==PIN
    with locked(),torch.inference_mode():
        torch.set_num_threads(2)
        torch.cuda.set_per_process_memory_fraction(.5)
        engine=RC16SemanticEngine()
        models={"original":engine.models["base"]}
        state=torch.load(BASE,map_location="cpu",weights_only=True)
        assert state["codes"]==CODES
        for seed in SEEDS:
            for arm in read(Path(OUT)/"policy.json").get("arms",["real","v32"] if "--v32" in sys.argv else ["real","v2","v3"]):
                name=str(seed)+"-"+arm
                ck=torch.load(Path(OUT)/(name+".pt"),map_location="cpu",weights_only=True)
                assert ck["seed"]==seed and ck["arm"]==arm
                m=net(36,len(state["speeds"]))
                m.load_state_dict(ck["weights"])
                models[name]=m.cuda().eval()
        for split in ("hold","auxiliary"):
            eval_panel(split,engine,models)
