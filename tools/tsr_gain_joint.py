"""Joint offline replay of both changed components. No parameter selection from test results."""
import time
from tsr_gain_train import *
from tsr_sem_rc16 import RC16SemanticEngine,_wire_paths
_wire_paths()
from rc15_accept import update,summarize,pr,BIZ,rank,match,short_side

def main():
    split=sys.argv[1] if len(sys.argv)>1 else "hold"
    prefix="auxiliary-" if split=="auxiliary" else ""
    truth=read(ROOT/"locked"/(split+".json"))
    assert len(truth)==(600 if prefix else 400)
    engines=RC16SemanticEngine()
    base=engines.models["base"]
    state=torch.load(BASE,map_location="cpu",weights_only=True)
    panels=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))))
    trace=defaultdict(list)
    for arm in ("real","sim"):
        models={"frozen":base}
        for seed in SEEDS:
            ck=torch.load(Path("paired")/(str(seed)+"-"+arm+".pt"),map_location="cpu",weights_only=True)
            model=net(36,len(state["speeds"]))
            model.load_state_dict(ck["weights"])
            models[str(seed)]=model.eval().cuda()
        boxes=read(Path("detector")/(prefix+arm+".json"))
        assert set(boxes)==set(r["sha"] for r in truth)
        for i,t in enumerate(truth):
            if i%100==0:print(arm,i,flush=True)
            raw=Path(t["path"]).read_bytes()
            assert digest(raw)==t["sha"]
            img=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
            det=boxes[t["sha"]]
            ranked,_=rank(dict(front=[g[0] for g in t["gt"]],ignore=t["ignore"]),[dict(box=b,score=v) for b,v in det])
            ids=match(ranked,.5)
            targets={k for k,g in enumerate(t["gt"]) if short_side(g[0])>=24}
            predictions=[k for (_,b,_),k in zip(ranked,ids) if short_side(b)>=24]
            trace[arm+"-image"].append([int(bool(targets.intersection(predictions))),int(bool(predictions)),int(bool(targets.intersection(predictions))),int(bool(targets))])
            for seed,m in models.items():
                engines.models["base"]=m
                out=engines.classify(img,[b for b,v in det],country=t["country"]) if det else []
                assert len(det)==len(out)
                mapping={tuple(x["box"]):x["code"] for x in out}
                table=defaultdict(lambda:defaultdict(Counter))
                update(t,det,mapping,table,Counter())
                key=arm+"-"+seed
                for size,groups in table.items():
                    for code,counts in groups.items():panels[key][t["country"]][size][code].update(counts)
                for group,keys in [("business",BIZ),("detect",["DETECT"])]:
                    trace[key+"-"+group].append([sum(table["combined"][k][j] for k in keys) for j in ("tp_pred","pred","tp_gt","gt")])
    results={k:summarize(v) for k,v in panels.items()}
    (Path("detector")/(prefix+"joint.json")).write_text(json.dumps(results))
    np.savez(Path("detector")/(prefix+"joint.npz"),**{k:np.array(v) for k,v in trace.items()})
    for key,v in results.items():
        print(key,pr(v["all"]["combined"]["DETECT"]),pr(v["all"]["combined"]["BUSINESS"]),flush=True)
if __name__=="__main__":
    for _ in range(180):
        if "complete" in Path("heads.log").read_text():break
        time.sleep(1)
    else:raise RuntimeError("heads not ready")
    with locked(),torch.inference_mode():
        cv2.setNumThreads(1)
        torch.set_num_threads(2)
        torch.cuda.set_per_process_memory_fraction(.45)
        main()
