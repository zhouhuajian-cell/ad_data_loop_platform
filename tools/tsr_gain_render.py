"""Offline V2 study. Pin the reviewed sample, shapes, assets and provenance."""
from tsr_gain_sources import *
import xml.etree.ElementTree as ET
import tsr_sim_v2 as sim
import fcntl
from tsr_review_indices import load_indices as _private_indices
from contextlib import ExitStack
from tsr_sim_qc3 import run as audit

targets=["Ban_NoEntry","Ban_Overtaking","Ban_TurnLeft","Ban_TurnRight","Ban_Turn","max_speed"]
indices={"AT":[0,2,1,5,6,8],"CZ":[16,18,17,21,22,24]}
# Reviewed on the deterministic contact sheet; drop occlusion, LED, truncated and dark faces.
excluded=None

def locked():
    lease=ExitStack()
    try:
        for path in ["/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"]:
            f=lease.enter_context(open(path,"r+"))
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BaseException:
        lease.close()
        raise
    return lease
def render():
    rejected=excluded if excluded is not None else _private_indices("tsr_gain_render_base")
    assert digest(Path(sim.__file__).read_bytes())=="eb1ff4fd47d478e5b5ee1d4f9937c2b9c9ffc0b7e62dd5162736d6066f645261"
    assets=read(Path("assets.json"))
    pairs=read(Path("sources.json"))
    assert len(pairs)==(345 if Path.cwd().name=="extra" else 311)
    out=Path.cwd()/"frames";out.mkdir()
    counts=Counter()
    attempts=[]
    used=Counter()
    results=[]
    for idx,r in enumerate(pairs):
        cc=r["country"]
        if cc not in indices:continue
        if idx in rejected or r["code"].startswith("Warning"):
            counts["source_review"]+=1;continue
        p=Path(r["path"])
        assert p.resolve()==p and RUN in p.parents
        xml=p.with_suffix(".xml").read_bytes()
        box=r["box"]
        obj=[o for o in ET.fromstring(xml).findall(".//TrafficSign/Object") if all(
            abs(a-float(o.get(k,"-1")))<.05 for a,k in zip(box,["edgePts00X","edgePts00Y","edgePts01X","edgePts01Y"]))]
        if len(obj)!=1 or any(obj[0].get(k)!=v for k,v in dict(shape="CIRCLE",isCovered="Level0",definition="obvious",isVirtualScene="false",labelType="POS").items()):
            counts["xml_review"]+=1;continue
        raw=p.read_bytes()
        assert digest(raw)==r["sha"]
        im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
        x,y,b,d=box
        if min(x,y,im.shape[1]-b,im.shape[0]-d)<6:
            counts["edge"]+=1;continue
        candidates=sorted([i for i in range(6) if targets[i]!=r["code"]], key=lambda i:(used[cc,i],(i-idx)%6))
        i=candidates[0]
        f=LIB/assets[indices[cc][i]]
        assert f.parent.name==cc and f.resolve()==f
        template=cv2.imread(str(f),-1)
        assert template.shape[2]==4
        res,reason=sim.clean_2d_render(im,box,"circle",template)
        counts[reason]+=1
        attempts.append(dict(idx=idx,reason=reason))
        if res is None:continue
        image,coords,mask,geo,fit=res
        used[cc,i]+=1
        outpath=out/("%03d.jpg"%idx)
        assert cv2.imwrite(str(outpath),image,[cv2.IMWRITE_JPEG_QUALITY,95])
        results.append(dict(idx=idx,original=str(p),path=str(outpath),sha=r["sha"],country=cc,
                     source_code=r["code"],src_box=box,box=coords,code=targets[i],number=(30 if cc=="AT" else 80) if i==5 else None,
                     xml_sha=digest(xml),template=str(f),asset_sha=digest(f.read_bytes()),output_sha=digest(outpath.read_bytes()),
                     renderer=sim.VERSION,geom=geo,fit=fit,group=r["group"],research_only=True))
    Path("result.jsonl").write_text("".join(json.dumps(r)+"\n" for r in results))
    Path("render.json").write_text(json.dumps(dict(counts=counts,attempts=attempts)))
    print(counts,len(results),used,flush=True)
def sheet():
    imgs=[]
    for line in Path("result.jsonl").read_text().splitlines():
        r=json.loads(line);x,y,b,d=r["box"];im=cv2.imread(r["path"])
        imgs.append((im[y-5:d+5,x-5:b+5],str(r["idx"])))
    if imgs:grid(imgs,12,75,"rendered.jpg")
if __name__=="__main__":
    cv2.setNumThreads(1)
    import os,sys
    if "--extra" in sys.argv:
        os.chdir("extra")
        excluded=_private_indices("tsr_gain_render_extra")
    render()
    sheet()
    with locked():
        print(audit(Path("result.jsonl"),Path("qc.jsonl"),device="0",batch=6),flush=True)
