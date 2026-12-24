"""Score the paired frozen sign-image outputs once per image digest."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from perception_validation import box_counts,metrics


def audit(root,reference,candidate):
    if set(reference)!=set(candidate) or not reference:
        raise ValueError("incomplete replay")
    sources={}
    for group in ("bddlight","gtsdb","mtsdfull","rtsdfull","ru","ownf","starline","sign"):
        paths=sorted((root/"images/val").glob(group+"_*.jpg"),key=lambda p:hashlib.sha256(p.name.encode()).digest())
        for path in [p for p in paths if (root/"labels/val"/(p.stem+".txt")).is_file()][:40]:
            sources[hashlib.sha256(path.read_bytes()).hexdigest()]=path
    if sources.keys()!=reference.keys():
        raise ValueError("source snapshot mismatch")
    outputs=[]
    for pred in (reference,candidate):
        total=[0]*4
        for key,path in sources.items():
            with Image.open(path) as im:
                w,h=im.size
            truth=[list(map(float,line.split())) for line in (root/"labels/val"/(path.stem+".txt")).read_text().splitlines() if line.strip()]
            for label in range(7):
                boxes=[[max(0,x-a/2),max(0,y-b/2),min(1,x+a/2),min(1,y+b/2)]
                       for k,x,y,a,b in truth if k==label]
                detected=[[x/w,y/h,u/w,v/h] for x,y,u,v,s,k in pred[key] if k==label]
                total=[a+b for a,b in zip(total,box_counts(boxes,detected,.5))]
        outputs.append(metrics(total))
    return dict(samples=len(sources),before=outputs[0],after=outputs[1],
                changed=sum(reference[k]!=candidate[k] for k in reference))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("dataset","baseline","predictions"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.dataset,json.loads(a.baseline.read_bytes())["sign"],json.loads(a.predictions.read_bytes()))))

