from pathlib import Path
import cv2,json,hashlib
from tsr34_noentry import paint
from tsr33_run import digest,rows,verify

def run(finish=None,output="noentry"):
    cv2.setNumThreads(1)
    folder=Path(output)
    folder.mkdir()
    with (folder/"result.jsonl").open("x") as f:
        for r in rows("circle/result.jsonl"):
            if r["code"]!="Ban_NoEntry":continue
            x,y,u,v=map(round,r["src_box"])
            left,top=max(0,x-10),max(0,y-10)
            roi=(slice(top,v+10),slice(left,u+10))
            raw=Path(r["original"]).read_bytes()
            assert digest(raw)==r["sha"] and digest(Path(r["template"]).read_bytes())==r["asset_sha"]
            import numpy as np
            orig=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
            p=paint(orig[roi],(x-left,y-top,u-left,v-top),cv2.imread(r["template"],-1),int(r["sha"][:8],16),finish)
            if p is None:
                print("abstained",r["idx"])
                continue
            out,meta,seam=p
            meta["v32_delta95"]=seam(cv2.imread(r["v32_path"])[roi])
            meta["v33_delta95"]=seam(cv2.imread(r["path"])[roi])
            print(r["idx"],meta["v32_delta95"],meta["delta95"])
            final=orig.copy()
            final[roi]=out
            dest=folder/(r["idx"]+".png")
            assert cv2.imwrite(str(dest),final,[cv2.IMWRITE_PNG_COMPRESSION,1])
            r.update(v33_path=r["path"],path=str(dest.resolve()),renderer="V3.5" if finish else "V3.4",noentry=meta,output_sha=digest(dest.read_bytes()))
            print(json.dumps(r),file=f,flush=True)
    if output!="split":verify(output)
if __name__=="__main__":run()
