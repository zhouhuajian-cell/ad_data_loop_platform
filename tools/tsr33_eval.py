"""Re-use the exact V3.2 matched pairs and country splits for V3.3."""
import json,sys
from pathlib import Path
from tsr33_run import rows
import tsr32_domain as domain

def triangles():
    updates={r["v32_sha"]:r for r in rows("triangle/result.jsonl")}
    pairs=rows("prev/all-domain/pairs.jsonl")
    assert len(pairs)==202 and len(updates)==237
    for p in pairs:
        s=updates[p["output_sha"]]
        for k in ("box","sha","country","code"):
            assert s[k]==p[k]
        p.update(path=s["path"],output_sha=s["output_sha"])
    result={cc:dict(n=sum(p['country']==cc for p in pairs)) for cc in domain.COUNTRIES}
    domain.evaluate(pairs,result)
    Path("triangle-gap.json").write_text(json.dumps(result,indent=2))
    print(result)

if __name__=="__main__":
    if sys.argv[1]=="triangle":triangles()
    else:
        import tsr_v3_gap as g
        assert len(rows("circle/result.jsonl"))==251
        g.cv2.setNumThreads(1)
        g.audit(True)
        result=json.loads(Path("gap.json").read_text())
        before=json.loads(Path("prev/gap.json").read_text())
        result["V3.3"]=result.pop("V3.2")
        result["V3.2"]=before["V3.2"]
        for cc in ("AT","CZ"):
            assert abs(result["V3.1"][cc]["auc"]-before["V3.1"][cc]["auc"])<1e-5
        Path("circle-gap.json").write_text(json.dumps(result,indent=2))
