"""Overlay separately persisted review predictions; never rewrite detector or human records."""
from contextlib import closing
import math
from pathlib import Path
import hashlib
import json
import sqlite3


BACK="Other·背面"
NOISE="非交通牌"
CHECK="待核实"
GROUPS=(BACK,NOISE,CHECK)


def attach(folder,state,rows,label=""):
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
    index=folder/"face-review.json"
    triage=json.loads(index.read_bytes()) if index.is_file() else None
    if triage and (triage["revision"]["job"]!=folder.name or len(triage["groups"])!=len(rows)):
        raise ValueError("标牌朝向分组与任务不匹配")
    section=label if label in GROUPS else ""
    votes={}
    human=folder/"tsr-human.sqlite3"
    annotation=None
    if triage and human.is_file():
        with closing(sqlite3.connect(human.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)) as db:
            if dict(db.execute("SELECT k,v FROM info")).get("job")!=folder.name:
                raise ValueError("人工复核任务不一致")
            votes={(sha,idx):(answer,code) for sha,idx,answer,code in db.execute(
                "SELECT sha,idx,answer,code FROM votes")}
            people=[dict(actor=name,count=count,unsure=unsure) for name,count,unsure in db.execute(
                "SELECT actor,count(*),sum(answer='unsure') FROM votes GROUP BY actor ORDER BY count(*) DESC")]
        annotation=dict(people=people,done=len(votes),total=sum(len(g) for g in triage["groups"].values()))
    filtered=[]
    stats={group:{"boxes":0,"frames":0} for group in ("",*GROUPS)}
    names=dict(binding["classes"])
    for key,zh in {"E_SIGN_PEDESTRIAN_ZONE_START":"步行区起点","E_SIGN_BICYCLE_STREET_START":"自行车道起点","E_SIGN_REGULATED_ZONE_START":"管制区起点","E_SIGN_REGULATED_ZONE_END":"管制区终点","WARNING_WINDINGROAD":"连续转弯","Warning_ContinuousTurns":"连续转弯"}.items():
        if key in names:names[key]=zh
    fixes={}
    overlay=folder/"review-corrections-v1.json"
    if overlay.is_file():
        record=json.loads(overlay.read_bytes())
        if record.get('job')==folder.name and record.get('version')==binding["version"]:
            fixes=record["changes"]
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
            hit["fine_name"]=names.get(hit.get("manual_label"),names[code])
            score=hit.get("fine_score")
            if score is None:score=hit.get("fine_conf")
            hit["fine_score"]=score if type(score) in (int,float) and math.isfinite(score) and 0<=score<=1 else None
            change=fixes.get(token+":"+str(i)) or {}
            if (change.get("from")==code and hit["review_box"]==change.get("box")
                    and not hit.get("manual_label") and not hit.get("human_answer")):
                if change.get('tag')=='check':
                    hit.update(needs_review=True,semantic_note='图案不清，请核实')
                else:
                    hit.update(label="Other",fine_name=change["name"],fine_code="Other",fine_bucket="Other",
                               predicted_fine_code=code,original_score=hit["fine_score"],fine_score=None,
                               semantic_note=change["note"],fine_decision="review_correction")
            elif hit.get("semantic_note") and hit.get("fine_decision")=="open_set" and code=="Other":
                hit["fine_name"]=hit.get("semantic_name") or names[code]
                hit["fine_score"]=None
            if hit["box"]!=hit["review_box"]:
                hit["detector_box"]=hit["box"]
                hit["box"]=hit["review_box"]
                corrected+=1
        if triage:
            groups=triage["groups"].get(token)
            if not groups or len(groups)!=len(hits):
                raise ValueError("标牌分组与检测框不一致")
            present=set()
            chosen=[]
            for i,(h,group) in enumerate(zip(hits,groups)):
                vote=votes.get((row["sha256"],i))
                if vote:
                    answer,code=vote
                    group={"front":"front","back":"back","reject":"junk","unsure":"unclear"}[answer]
                    h["human_answer"]=answer
                    if answer=="front":
                        h.update(label=code,manual_label=code,fine_name=names[code],needs_review=False)
                target={"back":BACK,"front":"","junk":NOISE,"ad":NOISE,
                        "artifact":NOISE,"unclear":CHECK,"back_suspect":CHECK}[group]
                h.update(source_index=i,face_group=group)
                stats[target]["boxes"]+=1
                present.add(target)
                if target:
                    h.update(predicted_fine_code=h.get("fine_code"),label=target,
                             fine_name=target,needs_review=True,priority=False)
                    if target==BACK:
                        h.update(fine_code="Other",fine_id=0,simulation_only=True)
                if target==section:
                    chosen.append(h)
            for group in present:
                stats[group]["frames"]+=1
            if chosen:
                filtered.append(dict(row,hits=chosen,score=max(h["score"] for h in chosen)))
    if triage:
        rows[:]=filtered
        state["faces"]=dict(section=section,counts=stats,annotation=annotation,pool_id=triage["pool_id"],
                            version=triage["revision"]["version"])
    progress=meta.get("progress",{})
    state["fine35"]=dict(version=binding["version"],classes=names,done=done,rows=len(triage["groups"]) if triage else len(rows),
                         boxes=total,classified=boxes,corrected=corrected,
                         completed=bool(progress.get("completed") and done==(len(triage["groups"]) if triage else len(rows))),
                         mode=progress.get("mode"),errors=progress.get("errors",0),
                         updated=progress.get("updated"))
