from pathlib import Path
import cv2,json,hashlib,sys
from collections import Counter
from tsr32_circle import restore
from tsr_gain_render import locked
import tsr_sim_qc3 as q
import tsr_v3_semantic_qc as j
import numpy as np
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    cv2.setNumThreads(1)
    root=Path.cwd()
    prev=root.parent/"tsr-v3-20261230"
    out=root/"circle"
    out.mkdir()
    counts=Counter()
    with (out/"result.jsonl").open("x") as f:
        for line in (prev/"rim/result.jsonl").open():
            r=json.loads(line)
            assert sha(r["template"])==r["asset_sha"] and sha(r["original"])==r["sha"]
            orig=cv2.imread(r["original"])
            cand=restore(orig,cv2.imread(r["template"],-1),r["src_box"],r["sha"])
            if cand is None:
                counts["geometry_hold"]+=1
                continue
            im,info=cand
            p=out/(r["idx"]+".png")
            # Apply the camera codec only inside the changed region, retain all
            # other decoded pixels exactly. Never re-encode adjacent signs.
            changed=np.any(im!=orig,axis=2)
            codec=cv2.imdecode(cv2.imencode(".jpg",im,[cv2.IMWRITE_JPEG_QUALITY,95])[1],1)
            im[changed]=codec[changed]
            assert cv2.imwrite(str(p),im,[cv2.IMWRITE_PNG_COMPRESSION,1])
            assert not np.any(cv2.imread(str(p))[~changed]!=orig[~changed])
            r.update(path=str(p),output_sha=sha(p),v31_path=r["path"],weather=info,renderer="V3.2")
            print(json.dumps(r),file=f)
            counts["rendered"]+=1
    print(counts,flush=True)
    with locked():
        print(q.run(out/"result.jsonl",out/"qc.jsonl","0",6),flush=True)
        print(j.run(out/"result.jsonl",out/"semantic.jsonl","cuda",24),flush=True)
if __name__=="__main__":main()
