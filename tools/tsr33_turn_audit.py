"""Audit only. Infer arrow orientation on an already identified turn sign.
Never use this as a detector, nor to override a rejecting classifier.
"""
import json,cv2,numpy as np
from pathlib import Path
from collections import Counter
LEFT,RIGHT="Ban_TurnLeft","Ban_TurnRight"

def direction(im):
    # The vertical stem and opposite upper arm must both be visible.
    if im.shape!=(64,64,3):raise ValueError("expected 12% padded crop")
    y,x=np.mgrid[:64,:64]
    x=x-31.5
    y=y-31.5
    b,g,r=cv2.split(im.astype("f"))
    gray=(r+g+b)/3
    neutral=(r-np.maximum(g,b)<22)
    center=(x*x+y*y<16**2)&neutral
    if center.sum()<150:return None
    lo,hi=np.percentile(gray[center],[6,85])
    if hi-lo<46:return None
    dark=np.clip((hi-gray)/(hi-lo),0,1)*neutral
    def delta(a,b):
        roi=(x*x+y*y<16**2)&(abs(x)>2)&(y>=a)&(y<b)
        return dark[roi&(x>0)].mean()-dark[roi&(x<0)].mean()
    bottom,top=delta(2,13),delta(-12,-2)
    if bottom>.16 and top<-.06:return LEFT
    if bottom<-.16 and top>.06:return RIGHT
    return None

if __name__=="__main__":
    import sys
    from tsr_gain_render import S
    sys.path.insert(0,str(S/"sign/code"))
    from rc12_signnet import crop
    cache=S/"sign/cache"
    summary={}
    for split in ("val",):
        arr=np.load(cache/(split+".npy"),mmap_mode="r")
        tr=json.loads((cache/(split+".json")).read_text())
        assert len(arr)==len(tr)
        records=[]
        for i,r in enumerate(tr):
            x,y,u,v=r["box"]
            if r["country"] not in ("AT","CZ") or r["code"] not in (LEFT,RIGHT) or min(u-x,v-y)<40:continue
            if "2M" not in r["group"] or "8M" in r["group"]:continue
            records.append([r["country"],r["code"],direction(arr[i])])
        summary[split]=records
        print(split,Counter(map(tuple,records)))
    out={}
    for r in map(json.loads,open("circle/result.jsonl")):
        if r["code"] not in (LEFT,RIGHT):continue
        z=crop(cv2.imread(r["path"]),r["box"])
        out[r["idx"]]=[r["country"],r["code"],direction(z)]
    print("sim",Counter(map(tuple,out.values())))
    summary["sim"]=out
    Path("turn-audit.json").write_text(json.dumps(summary))
