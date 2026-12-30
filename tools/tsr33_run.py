"""Replay the entire V3.2 render population with a matched sensor response."""
import cv2,json,hashlib,sys,os
from pathlib import Path
import numpy as np
from tsr33_camera import response
from tsr32_circle import restore
from tsr32_tri import render

def rows(p):return list(map(json.loads,Path(p).read_text().splitlines()))
def digest(buf):return hashlib.sha256(buf).hexdigest()
def synth(shape):
    cv2.setNumThreads(1)
    out=Path(shape)
    out.mkdir()
    points={r["index"]:r for r in rows("geom/atcz.jsonl")}
    with (out/"result.jsonl").open("x") as f:
        for i,r in enumerate(rows(Path("prev")/shape/"result.jsonl")):
            raw=Path(r["original"]).read_bytes()
            assert digest(raw)==r["sha"]
            orig=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
            key=int(r["sha"][:8],16)
            if shape=="triangle":
                truth=points[int(r["idx"][1:])]
                assert truth["sha"]==r["sha"]
                sim,box,meta=render(orig,truth["points"],cv2.imread(r["asset"],-1),key)
                assert box==r["box"]
            else:
                assert digest(Path(r["template"]).read_bytes())==r["asset_sha"]
                sim,meta=restore(orig,cv2.imread(r["template"],-1),r["src_box"],r["sha"])
                assert meta["scale_x"]==meta["scale_y"]
            x,y,u,v=map(round,r["src_box"])
            left,top=max(0,x-16)//8*8,max(0,y-16)//8*8
            roi=np.s_[top:v+16,left:u+16]
            a,b=orig[roi],sim[roi]
            mask=np.any(a!=b,axis=2)
            assert mask.any()
            z,stats=response(a,b,mask,key)
            codec=cv2.imdecode(cv2.imencode(".jpg",z,[cv2.IMWRITE_JPEG_QUALITY,95])[1],1)
            assert np.array_equal(z[~mask],a[~mask])
            final=orig.copy()
            final[roi][mask]=codec[mask]
            assert not np.any(final[roi][~mask]!=a[~mask])
            dest=out/(r["idx"]+".png")
            ok,buf=cv2.imencode(".png",final,[cv2.IMWRITE_PNG_COMPRESSION,1])
            assert ok and not dest.exists()
            dest.write_bytes(buf)
            r.update(v32_path=r["path"],path=str(dest.resolve()),output_sha=digest(buf),
                     camera=stats,renderer="V3.3",v32_sha=r["output_sha"])
            print(json.dumps(r,allow_nan=False),file=f,flush=True)
            if i%50==0:print(shape,i,r["idx"])
    print("completed",shape,i+1)

def verify(shape):
    from tsr_gain_render import locked
    import tsr_sim_qc3 as q,tsr_v3_semantic_qc as j
    out=Path(shape)
    with locked():
        print(q.run(out/"result.jsonl",out/"qc.jsonl","0",6))
        print(j.run(out/"result.jsonl",out/"semantic.jsonl","cuda",24))

if __name__=="__main__":
    if sys.argv[1]=="qc":verify(sys.argv[2])
    else:synth(sys.argv[1])
