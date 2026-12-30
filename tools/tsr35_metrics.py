"""Aggregate independent real test panels. Never use simulation scores as ground truth."""
from pathlib import Path
from tsr33_metrics import score
import numpy as np
import json

def panel(folder,split):
    raw=np.load(folder/(split+".npz"))
    data=json.loads((folder/(split+".json")).read_text())
    result={}
    for arm in ("original","real","v34","v35"):
        keys=["rc16-original"] if arm=="original" else ["rc16-"+str(i)+"-"+arm for i in (4201,4202,4203)]
        a=np.stack([raw[k] for k in keys])
        assert len(a[0])==dict(hold=400,auxiliary=600)[split]
        assert (a[:,:,3]==raw["rc16-original"][:,3]).all()
        entry=[data[k]["all"]["combined"]["Ban_NoEntry"] for k in keys]
        amounts=np.array([[x[k] for k in ("tp_pred","pred","tp_gt","gt")] for x in entry])
        detail=score(amounts[:,None,:])
        result[arm]=dict(box=score(a).mean(0).tolist(),image=score(a>0).mean(0).tolist(),
                         noentry=detail.mean(0).tolist(),seeds=score(a).tolist(),counts=entry)
        print(split,arm,np.round([result[arm][k] for k in ("box","image","noentry")],3).flatten(),amounts[0])
    return result

if __name__=="__main__":
    folder=Path("final/mixed")
    result={s:panel(folder,s) for s in ("hold","auxiliary")}
    Path("scores.json").write_text(json.dumps(result,indent=2))
