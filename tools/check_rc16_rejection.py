"""Read-only inference replay with the staged or installed engine, plus overlay contract checks."""
from collections import Counter, defaultdict
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import json, sys, hashlib
import numpy as np
import cv2
from rc10_frame import isolate
isolate()
import run_fine35_rc16 as runner
import fine35
from tsr_sem_rc16 import _wire_paths
_wire_paths()
from rc15_measure import ROOT, BIZ, update, summarize, pr
from rc16_abstain import decide

job = Path(sys.argv[1])
rows = json.loads((job/"rows.json").read_bytes())
cfg = json.loads((job/"status.json").read_bytes())["config"]
net = runner.model("rc16")
for k, code in enumerate(net.codes):
    scores = {key: np.eye(36)[k:k+1] for key in ("base","whole","extended","real","control","probe","weak0","weak1")}
    assert decide(code,net.codes,scores,0,0)[0] == (code if code in BIZ else "Other")
    assert decide(code,net.codes,scores,0,1)[0] == "Other"
    assert decide(code,net.codes,{k:v*0 for k,v in scores.items()},0,0)[0] == "Other"
print("all taxonomy decisions passed",flush=True)
for mode in ("lite","full"):
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        state = dict(config=cfg)
        result = runner.run_job(Path(tmp),rows,cfg["tsr_route"]["sha256"],mode=mode)
        sample = json.loads(json.dumps(rows))
        fine35.attach(Path(tmp),state,sample)
        assert state["fine35"]["completed"] and result["version"]=="rc16sem-"+mode+"-v2"
        for r in sample:
            upper, lower = sorted(r["hits"],key=lambda h:h["box"][1])
            assert upper["fine_code"]=="Other" and upper["fine_bucket"]=="Other"
            assert lower["fine_code"]=="E_SIGN_ALL_RESTRICTIONS_END"
        print("rocks", mode, result,flush=True)
assert net._giant_net is None
if "--smoke" in sys.argv:
    sys.exit(0)
other=ROOT.parent/"rc18_20261230"
exclude = {x["sha"] for s in ("site","hold","auxiliary","cal","extended","transfer")
           for x in json.loads((ROOT/"cache"/s/"index.json").read_bytes())}
exclude.update(r["sha256"] for r in rows)
cv2.setNumThreads(1)
for split,idx,gt in [
    ("disjoint",other/"cache/unseen_atcz/index.json",other/"locked/unseen_atcz.json"),
    ("hold",ROOT/"cache/hold/index.json",ROOT/"locked/hold.json")]:
    gold={r["sha"]:r for r in json.loads(gt.read_bytes())}
    selected=[r for r in json.loads(idx.read_bytes()) if split=="hold" or r["sha"] not in exclude]
    assert len(selected)==(400 if split=="hold" else 90)
    totals=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))))
    for mode in ("lite","full"):
        with net.full_session() if mode=="full" else nullcontext():
            for row in selected:
                t=gold[row["sha"]]
                det=row["M"]
                raw=Path(t["path"]).read_bytes()
                assert hashlib.sha256(raw).hexdigest()==row["sha"]
                im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
                p=net.classify(im,[b for b,q in det],country=row["country"],mode=mode) if det else []
                assert len(p)==len(det)
                for name in ("proposed","code"):
                    labels={tuple(b):v[name] if v[name] in BIZ else "Other" for (b,q),v in zip(det,p)}
                    update(t,det,labels,totals[mode+"-"+name][row["country"]],Counter())
    report={}
    for key,val in totals.items():
        table=summarize(val)["all"]
        report[key]=table
        print(split,len(selected),key,pr(table["combined"]["BUSINESS"]),table["combined"]["BUSINESS"],pr(table["all"]["BUSINESS"]),flush=True)
    assert len({str(x["all"]["DETECT"]) for x in report.values()})==1
    Path("gpu-"+split+".json").write_text(json.dumps(report))
