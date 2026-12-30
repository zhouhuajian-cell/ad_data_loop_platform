"""Fixed M-box paired replay with the original RC15 metrics. No writes to frozen panels."""
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
import numpy as np
import tsr_sem_rc16 as engine
engine._wire_paths()
from rc15_accept import ROOT, G, datasets, CODES, BIZ, recognize, styled, update, summarize, pr
from rc16_rare import refine
from rc16_abstain import bank, decide


def replay(split, floors):
    totals = defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))))
    reasons = defaultdict(Counter)
    crops = np.load(ROOT / "cache" / split / "crop.npy", mmap_mode="r")
    style = np.load(G / (split+"-style.npy"), mmap_mode="r")
    # Archived probes used 140px. Recompute just the selected M boxes at live 224px.
    import torch
    from rc16_negative_bank import features as embed
    index = json.loads((ROOT / "cache" / split / "index.json").read_bytes())
    indices=[]
    offset=0
    for item in index:
        indices.extend(offset+item["boxes"].index(b) for b,q in item["M"])
        offset+=len(item["boxes"])
    features=np.zeros((len(crops),768),dtype="f")
    probe=np.zeros((len(crops),36),dtype="f")
    with torch.inference_mode():
        for start in range(0,len(indices),64):
            ids=indices[start:start+64]
            features[ids]=embed(net,crops[ids])
            vec=torch.nn.functional.normalize(torch.from_numpy(features[ids]).to(net.device)-net._probe_mean,dim=1)*16.
            probe[ids]=net._probe_head(vec).softmax(1).cpu().numpy()
    sim = (features @ bank().T).max(axis=1)
    assert len(crops)==len(style)==len(features)
    negatives = {x["sha"] for x in json.loads(Path("negatives.json").read_bytes())}
    seen = set()
    at = 0
    for row, truth, sc in datasets(split):
        assert row["sha"] not in negatives
        seen.add(row["sha"])
        n = len(row["boxes"])
        det = row["M"]
        ids = {tuple(b):j for j,b in enumerate(row["boxes"])}
        ix = [ids[tuple(b)] for b,q in det]
        boxes = [b for b,q in det]
        ss = {k:v[ix] for k,v in sc.items()}
        ss["probe"]=probe[at:at+n][ix]
        for mode in ("lite","full"):
            emb = style[at:at+n][ix] if mode=="full" else np.zeros((len(ix),36),dtype="f")
            raw = styled(ss,boxes,emb,"guarded") if mode=="full" else recognize(ss,boxes,"fusion-guard")
            base = refine(dict(country=row["country"],boxes=boxes),ss,emb,raw,crops[at:at+n][ix])
            for floor in [None]+floors:
                key = mode+("-old" if floor is None else "-"+str(floor))
                pred = {}
                for j, b in enumerate(boxes):
                    code = base[j] if base[j] in BIZ else "Other"
                    if floor is not None:
                        code, reason = decide(code,CODES,ss,j,sim[at+ix[j]],floor,emb[j])
                        reasons[key][reason]+=1
                    pred[tuple(b)] = code
                update(truth,det,pred,totals[key][row["country"]],Counter())
        at += n
    assert at == len(sim)
    results = {key:summarize(val)["all"] for key,val in totals.items()}
    for k,data in results.items():
        print(split,len(seen),k, " ".join("/".join("%.2f"%v if v!=None else "-" for v in pr(data[band][cat]))
              for band,cat in [("combined","BUSINESS"),("all","BUSINESS"),("combined","Warning_ConstructionSign")]),
              data["combined"]["BUSINESS"], dict(reasons[k]),flush=True)
    Path(split+"-pr.json").write_text(json.dumps(dict(count=len(seen),data=results,reasons=reasons)))
    return seen


if __name__=="__main__":
    net=engine.RC16SemanticEngine()
    dev = sys.argv[1]=="dev"
    prior=set()
    for s in (["cal"] if dev else ["cal","hold","auxiliary","extended","site"]):
        current=replay(s,[.46,.5,.55,.6,.65,.7] if dev else [float(sys.argv[1])])
        print("exact prior overlap",s,len(current & prior),flush=True)
        prior.update(current)
