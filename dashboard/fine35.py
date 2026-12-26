"""Overlay separately persisted review predictions; never rewrite detector or human records."""
from contextlib import closing
import hashlib
import json
import sqlite3


def attach(folder,state,rows):
    file=folder/"fine35-2.sqlite3"
    if not file.is_file():
        return
    with closing(sqlite3.connect(file.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)) as db:
        meta={k:json.loads(v) for k,v in db.execute("SELECT name,value FROM metadata")}
        binding=meta.get("binding")
        if not binding:
            return
        if (binding["job"]!=folder.name or binding["detector"]!=state["config"].get("tsr_route",{}).get("sha256")
                or len(binding["classes"])!=35 or not binding.get("review_only")):
            raise ValueError("细分类与检测任务绑定不符")
        predictions=dict(db.execute("SELECT id,result FROM predictions"))
    names=binding["classes"]
    done=total=boxes=corrected=0
    for row in rows:
        hits=row["hits"]
        total+=len(hits)
        token=row["sha256"]+":"+hashlib.sha256(json.dumps(
            [h["box"] for h in hits],separators=(",",":")).encode()).hexdigest()
        values=json.loads(predictions[token]) if token in predictions else []
        if values and len(values)!=len(hits):
            raise ValueError("细分类与原始检测框数量不符")
        if values:
            done+=1
        for i,hit in enumerate(hits):
            hit["detector_label"]=hit["label"]
            if not values:
                hit["label"]="待细分"
                continue
            result=values[i]
            code=result["fine_code"]
            if code not in names or result["fine_model"]!=binding["version"]:
                raise ValueError("分类版本不符")
            boxes+=1
            hit.update(result)
            hit["label"]=hit.get("manual_label") or code
            hit["fine_name"]=names[code]
            if hit["box"]!=hit["review_box"]:
                hit["detector_box"]=hit["box"]
                hit["box"]=hit["review_box"]
                corrected+=1
    progress=meta.get("progress",{})
    state["fine35"]=dict(version=binding["version"],classes=names,done=done,rows=len(rows),
                         boxes=total,classified=boxes,corrected=corrected,
                         completed=bool(progress.get("completed") and done==len(rows)),
                         mode=progress.get("mode"),errors=progress.get("errors",0),
                         updated=progress.get("updated"))
