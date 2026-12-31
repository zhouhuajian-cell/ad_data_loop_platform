"""Export a portable, model-blind presence review and import decisions bound to the freeze."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from tsr_country import PRIORITY,digest


def export(root, destination):
    rows=[]
    seen=set()
    with ZipFile(destination,"x") as z:
        for cc in PRIORITY:
            manifest=root/cc/"samples.json"
            if not manifest.exists():
                continue
            for row in json.loads(manifest.read_bytes()):
                sha=row["sha"]
                if sha in seen:
                    continue
                path=manifest.parent/(sha+".jpg")
                if digest(path)!=sha or row["country"]!=cc:
                    raise ValueError("source or country mismatch")
                seen.add(sha)
                name=cc+"/"+sha+".jpg"
                z.write(path,name)
                rows.append(dict(country=cc,sha=sha,image=name))
        payload=json.dumps(rows,sort_keys=True)
        freeze=hashlib.sha256(payload.encode()).hexdigest()
        z.writestr("frames.json",payload)
        template=Path(__file__).with_name("tsr_blind_review.html").read_text(encoding="utf8")
        z.writestr("index.html",template.replace("__ROWS__",payload).replace("__FREEZE__",freeze))
    print(len(rows),freeze)


def verify(frames, reviews):
    source=json.loads(frames.read_bytes())
    doc=json.loads(reviews.read_bytes())
    if not source or digest(frames)!=doc["freeze"]:
        raise ValueError("review belongs to another batch")
    keys={r["sha"] for r in source}
    if set(doc["decisions"])!=keys or len(keys)!=len(source):
        raise ValueError("review incomplete or duplicated")
    if any(x not in ("present","absent","unclear") for x in doc["decisions"].values()):
        raise ValueError("invalid decision")
    return [dict(row,decision=doc["decisions"][row["sha"]]) for row in source]


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("destination",type=Path)
    args=p.parse_args()
    export(args.root,args.destination)
