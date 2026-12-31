"""Post-run back-routing diagnostic for frozen holdouts, never deployment evidence."""
from collections import Counter
from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_v4_train import read,TEST_PIN
from tsr_country import digest
from tsr_mining import iou


def postcheck(v,run):
    manifest=Path((run/"candidate.txt").read_text())
    release=manifest.parent.name
    root=run/"review"/release
    dataset=v/"holdout-all/test.json"
    if digest(dataset)!=TEST_PIN or digest(manifest)!=release:
        raise ValueError("wrong test or release")
    report=read(root/"scores.json")
    if report["release"]!=release or report["test"]!=TEST_PIN:
        raise ValueError("wrong replay")
    counts={}
    for cc,items in read(dataset).items():
        data=read(root/(cc+".json"))
        c=Counter()
        if set(data)!={i["sha"] for i in items}:
            raise ValueError("incomplete prediction set")
        for item in items:
            for hit in data[item["sha"]]:
                state=hit["decision"]
                c[state]+=1
                if hit.get("detail"):
                    c["detail"]+=1
                if hit.get("triangle_protected"):
                    c["triangle_protected"]+=1
                if state=="back":
                    if not hit["simulation_only"] or hit["fine_code"]!="Other":
                        raise ValueError("unisolated back")
                if state in ("reject","back") and any(iou(hit["box"],gt["box"])>=.5 for gt in item["objects"]):
                    c[state+"_gt_overlap"]+=1
        counts[cc]=c
    counts["INT8"]=sum((c for cc,c in counts.items() if cc!="RO"),Counter())
    out=dict(release=release,test=TEST_PIN,counts=counts)
    (root/"back-audit.json").write_text(json.dumps(out,indent=2))
    print(counts)


if __name__=="__main__":
    postcheck(Path(sys.argv[1]),Path.cwd())
