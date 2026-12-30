from pathlib import Path
import cv2,json,hashlib,numpy as np
from collections import Counter
from tsr32_tri import ASSETS,render
from tsr_gain_render import locked
from tsr_sim_qc3 import run as verify
from tsr_v3_semantic_qc import run as judge

def read(p):return [json.loads(x) for x in Path(p).open()]
def digest(data):return hashlib.sha256(data).hexdigest()
def generate():
    out=Path.cwd()/"triangle"
    out.mkdir()
    (out/"frames").mkdir()
    demand=Counter()
    for d in json.load(open("geom/demand.json"))["rows"]:
        if d["target"] and d["size"]!="small":demand[d["country"],d["code"]]+=d["count"]
    inputs=read("geom/atcz.jsonl")
    chosen=set()
    counts=Counter()
    reasons=Counter()
    source_counts=Counter()
    with (out/"result.jsonl").open("x") as fp:
        for r in sorted(inputs,key=lambda x:digest((x["sha"]+"v32").encode())):
            cc=r["country"]
            if not r["clear_front"] or r["orientation"]!="up" or r["sha"] in chosen:continue
            x,y,u,v=r["box"]
            if min(u-x,v-y)<36 or r['code'] in ("Other","Hard_recog") or source_counts[cc]>=180:continue
            # Reserve source groups for independent real-reference matching.
            if r["code"] in ASSETS[cc] and int(r['sha'][:2],16)<160:continue
            options=[k for k in ASSETS[cc] if k!=r["code"]]
            code=min(options,key=lambda k:((counts[cc,k]+1)/(1+demand[cc,k])**.6,k))
            p=Path(r['path'])
            raw=p.read_bytes()
            assert digest(raw)==r["sha"] and digest(p.with_suffix(".xml").read_bytes())==r["xml_sha"]
            asset=Path("/data/tsr_library_v2")/ASSETS[cc][code]
            img=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
            res=render(img,r["points"],cv2.imread(str(asset),-1),int(r["sha"][:8],16))
            if res is None:
                reasons['geometry']+=1
                continue
            image,box,meta=res
            key="T"+str(r["index"])
            dest=out/"frames"/(key+".jpg")
            assert cv2.imwrite(str(dest),image,[cv2.IMWRITE_JPEG_QUALITY,95])
            record=dict(idx=key,path=str(dest),original=str(p),sha=r["sha"],output_sha=digest(dest.read_bytes()),
                box=box,src_box=r["box"],old_box=r["old_box"],code=code,source_code=r["code"],country=cc,
                number=None,group=r["group"],shape="triangle",meta=meta,asset=str(asset),research_only=True)
            print(json.dumps(record,allow_nan=False),file=fp)
            chosen.add(r["sha"]);counts[cc,code]+=1;source_counts[cc]+=1
    print(source_counts,counts,reasons,flush=True)
    with locked():
        print(verify(out/"result.jsonl",out/"qc.jsonl","0",6),flush=True)
        print(judge(out/"result.jsonl",out/"semantic.jsonl","cuda",24),flush=True)
if __name__=="__main__":
    cv2.setNumThreads(1);generate()
