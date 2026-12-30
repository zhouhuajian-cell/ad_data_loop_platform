"""Aggregate the local audit ledger and bind each admitted crop to its output and QC."""
import json,csv
from pathlib import Path
from collections import Counter
import hashlib
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    gallery=json.loads(Path("gallery/pairs.json").read_bytes())
    allowed={p["sim_sha"] for p in gallery}
    runs=json.loads(Path("detector/pairs.json").read_bytes())
    det={r["sha"] for r in runs if r["sim"]}
    counts=Counter()
    actual=set()
    starts=Counter()
    gate=Counter()
    with open("qc-results.csv","w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["编号","国家","原始标签","仿真目标","独立QC3定位","定位分数","IoU","像素质检","原因","语义训练候选","检测训练配对","原图SHA256","仿真SHA256"])
        for label,folder in (("A",Path(".")),("B",Path("extra"))):
            a=(folder/"result.jsonl").read_text().splitlines()
            b=(folder/"qc.jsonl").read_text().splitlines()
            assert len(a)==len(b)
            for x,y in zip(a,b):
                r,q=json.loads(x),json.loads(y)
                assert r["sha"]==q["sha"]==sha(r["original"])
                assert r["output_sha"]==q["output_sha"]==sha(r["path"])
                assert r["xml_sha"]==sha(Path(r["original"]).with_suffix(".xml"))
                assert r["asset_sha"]==sha(r["template"])
                assert q["accepted"]==(r["output_sha"] in allowed)
                if q["accepted"]:
                    actual.add(r["sha"])
                    counts[r["country"]]+=1
                    starts[r["group"]]+=1
                gate[q["pixel"]["reason"].split("_")[0]]+=1
                w.writerow([label+str(r["idx"]),r["country"],r["source_code"],r["code"],q["matched"],round(q["conf"],5),round(q["iou"],5),q["pixel_ok"],q["pixel"]["reason"],q["accepted"],r["sha"] in det,r["sha"],r["output_sha"]])
    assert len(actual)==123 and len(det)==94 and det<=actual
    print(dict(counts),len(starts),dict(gate),flush=True)
if __name__=="__main__":main()
