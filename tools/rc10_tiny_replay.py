"""Read-only exploratory ablation. Run alongside rc10_pr_fusion.py on CPU.
Threshold 0 means unchanged, 1.01 excludes all sub-16px detections.
"""
from rc10_pr_fusion import load, measure, confidence, Policy

if __name__ == "__main__":
    for panel in ("native","external","site"):
     data=load(panel)
     for country in ("RO","all"):
      group=[v for v in data.values() if v[0]==country or country=="all"]
      if not group: continue
      for threshold in (0,.98,1.01):
       stream=[]
       for cc,n,hits in group:
        ranked=[]
        for h,ids in hits:
         x,y,u,v=h['box'];score=confidence(h,Policy())
         if min(u-x,v-y)<16 and score<threshold: continue
         ranked.append((score,ids))
        stream.append((cc,n,sorted(ranked,key=lambda p:-p[0])))
       r=measure(stream,.89,True)
       print(panel,country,threshold,*[tuple(round(v*100,2) if k in ('p','r') else v for k,v in r[unit].items()) for unit in ('image','box')])
