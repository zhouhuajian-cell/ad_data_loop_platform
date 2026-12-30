"""Audit the A/B counters and export reproducible per-class summaries."""
import csv,json,sys
import numpy as np
from pathlib import Path

def main(folder):
    data=folder/"metrics"
    seeds=json.loads((data/"policy.json").read_bytes())["seeds"]
    counts=json.loads((data/"joint.json").read_bytes())
    def pr(x):
        return 100*x[...,::2]/x[...,1::2]
    rng=np.random.default_rng(20261230)
    summary={}
    panels=["joint","auxiliary-joint"] if (data/"auxiliary-joint.npz").exists() else ["joint"]
    for panel in panels:
        values=dict(np.load(data/(panel+".npz")))
        n=len(values["real-image"])
        assert n==(400 if panel=="joint" else 600)
        boot=rng.integers(0,n,(5000,n))
        for label,suffixes in [("image",["image"]),("detector",["4201-detect"]),("joint",[str(k)+"-business" for k in seeds])]:
            a,b=[np.stack([values[arm+"-"+suffix] for suffix in suffixes]) for arm in ("real","sim")]
            x,y=[pr(v.sum(1)).mean(0) for v in (a,b)]
            def resample(v):
                return np.mean([pr(seed[boot].sum(1)) for seed in v],axis=0)
            ci=np.percentile(resample(b)-resample(a),[2.5,97.5],axis=0)
            summary[panel+"-"+label]=dict(real=x.tolist(),sim=y.tolist(),diff=(y-x).tolist(),interval=ci.tolist(),changed=int((a!=b).any(2).any(0).sum()))
            print(panel,label,x.round(3),y.round(3),ci.round(3).tolist())
    (folder/"summary.json").write_text(json.dumps(summary,indent=2))
    with (folder/"metrics.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["测试集","模式","国家","尺寸","类别","GT","预测数","正确预测数","召回GT数","精确率%","召回率%"])
        for split in panels+["hold","auxiliary","site"]:
            d=json.loads((data/(split+".json")).read_bytes())
            for arm,groups in d.items():
                for cc,group in groups.items():
                    for band,table in group.items():
                        for k,m in table.items():
                            w.writerow([split,arm,cc,band,k,m["gt"],m["pred"],m["tp_pred"],m["tp_gt"],
                                        round(100*m["tp_pred"]/m["pred"],5) if m["pred"] else "",
                                        round(100*m["tp_gt"]/m["gt"],5) if m["gt"] else ""])
    for cat in ["DETECT","BUSINESS","Other","max_speed","Ban_Overtaking","Ban_NoEntry","Ban_TurnLeft","Ban_TurnRight","Ban_Turn"]:
        print(cat,[(t["gt"],t["pred"],t["tp_gt"],t["tp_pred"]) for t in [counts[arm+"-4201"]["all"]["combined"][cat] for arm in ("real","sim")]])
if __name__=="__main__":main(Path(sys.argv[1]))
