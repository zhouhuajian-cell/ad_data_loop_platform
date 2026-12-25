"""Blind, version-bound validation in the existing frame annotation page."""
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
import time
from contextlib import closing

ROOT=Path("/data/avsynth/state/road-review/rc3")
BATCH="road-rc3"
SIZE=15
SPLITS=("independent","diagnostic","training","south")
CLASSES=("锥桶","路桩","减速带")


def load(folder=None):
    folder=folder or ROOT
    raw=(folder/"manifest.json").read_bytes()
    seal=hashlib.sha256(raw).hexdigest()
    if seal!=(folder/"manifest.sha256").read_text().strip():
        raise ValueError("回归集版本校验失败")
    data=json.loads(raw)
    if data["labels"]!=list(CLASSES) or len({r["sha256"] for r in data["items"]})!=len(data["items"]):
        raise ValueError("回归数据异常")
    return seal,data["items"]


def batches():
    seal,items=load()
    records={seal:items}
    if (ROOT/"south"/"manifest.json").is_file():
        extra,more=load(ROOT/"south")
        if extra==seal or any(r["split"]!="south" for r in more) or (
                {r["sha256"] for r in items}&{r["sha256"] for r in more}):
            raise ValueError("跨区样本与原验收集重复")
        records[extra]=more
    return records


def image(row):
    folder=ROOT/"south" if row["split"]=="south" else ROOT
    raw=(folder/"frames"/(row["sha256"]+".jpg")).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=row["sha256"]:
        raise ValueError("原图已变化，请重新核对")
    return raw


def overlap(a,b):
    x,y,u,v=a
    l,t,r,d=b
    inter=max(0,min(u,r)-max(x,l))*max(0,min(v,d)-max(y,t))
    return inter/((u-x)*(v-y)+(r-l)*(d-t)-inter)


def match(truth,pred):
    # Maximal cardinality at IoU >= 0.5, with each instance counted once.
    edges=[[i for i,p in enumerate(pred) if overlap(t,p)>=.5] for t in truth]
    owners={}
    def assign(j,visited):
        for i in edges[j]:
            if i in visited:continue
            visited.add(i)
            if i not in owners or assign(owners[i],visited):
                owners[i]=j
                return True
        return False
    for j in range(len(truth)):assign(j,set())
    return len(owners)


def score(rows,votes):
    result=[]
    for label in CLASSES:
        for unit in ("frame","box"):
            if unit=="box" and any(votes[r["sha256"]][label]["boxes"] is None for r in rows):
                continue
            row=dict(label=label,unit=unit)
            for side in ("baseline","candidate"):
                tp=fp=fn=tn=0
                for item in rows:
                    vote=votes[item["sha256"]][label]
                    truth=vote["boxes"] if unit=="box" else vote["present"]
                    pred=item[side][label]
                    hits=match(truth,pred) if unit=="box" else int(bool(truth and pred))
                    tp+=hits
                    fp+=(len(pred) if unit=="box" else int(bool(pred)))-hits
                    fn+=(len(truth) if unit=="box" else int(bool(truth)))-hits
                    tn+=int(not truth and not pred)
                row[side]=dict(tp=tp,fp=fp,fn=fn,tn=tn,p=tp/(tp+fp) if tp+fp else None,
                               r=tp/(tp+fn) if tp+fn else None)
            old,new=row["baseline"],row["candidate"]
            if any(v[k] is None for v in (old,new) for k in ("p","r")):
                row["status"]="样本不足"
            elif any(new[k]<old[k] for k in ("p","r")):
                row["status"]="下降"
            elif min(new["p"],new["r"])<.85:
                row["status"]="未达门槛"
            else:
                row["status"]="未下降"
            result.append(row)
    return result


def validate(boxes,row):
    if not isinstance(boxes,list) or len(boxes)>256:
        raise ValueError("无效框列表")
    seen=set()
    for b in boxes:
        if (not isinstance(b,list) or len(b)!=4 or
                not all(type(x) in (int,float) and math.isfinite(x) and 0<=x<=1 for x in b)
                or (b[2]-b[0])*row["width"]<2 or (b[3]-b[1])*row["height"]<2 or tuple(b) in seen):
            raise ValueError("框重复、过小或超出原图")
        seen.add(tuple(b))


def decode_vote(revision,payload):
    if isinstance(payload,dict):
        return dict(revision=revision,boxes=None,present=payload["present"])
    return dict(revision=revision,boxes=payload,present=None if payload is None else bool(payload))


def review(split,page,body=None,category=""):
    manifests=batches()
    items=[r for batch in manifests.values() for r in batch]
    results=split=="results"
    if (not results and split not in SPLITS) or type(page)!=int or page<1 or category not in ("",*CLASSES):
        raise ValueError("无效批次或页码")
    owner={r["sha256"]:seal for seal,group in manifests.items() for r in group}
    detected=[r for r in items if any(r["candidate"].values())]
    detected.sort(key=lambda r:(r["split"]=="training",-sum(map(len,r["candidate"].values()))))
    rows=([r for r in detected if not category or r["candidate"][category]] if results
          else [r for r in items if r["split"]==split])
    start=(page-1)*SIZE
    if start>=len(rows):raise ValueError("超出页码")
    seal=owner[rows[0]["sha256"]]
    with closing(sqlite3.connect(ROOT/"reviews.sqlite3",timeout=8)) as db,db:
        db.execute("""CREATE TABLE IF NOT EXISTS votes(
          revision INTEGER PRIMARY KEY,seal TEXT,sha TEXT,label TEXT,boxes TEXT,created REAL)""")
        db.execute("CREATE TABLE IF NOT EXISTS assisted(revision INTEGER PRIMARY KEY)")
        db.execute("BEGIN IMMEDIATE" if body else "BEGIN")
        votes={r["sha256"]:{} for r in items}
        for batch_id in manifests:
            for rev,key,label,payload in db.execute(
                    "SELECT revision,sha,label,boxes FROM votes WHERE seal=? ORDER BY revision",(batch_id,)):
                votes[key][label]=decode_vote(rev,json.loads(payload))
        if body:
            key=body.get("sha256")
            row=next((r for r in rows[start:start+SIZE] if r["sha256"]==key),None)
            if not row:raise ValueError("当前页未找到原图")
            if body.get("seal")!=owner[key] or body.get("action")!="learn_boxes":
                raise ValueError("版本已改变，请刷新")
            image(row)
            decision=body.get("decision")
            label=body.get("label")
            boxes=body.get("boxes")
            validate(boxes,row)
            if body.get("complete") is not True or decision not in ("save","absent","withdraw","all_absent","accept_predictions","accept_frame","with_target","without_target"):
                raise ValueError("请确认完整标注")
            if bool(boxes)!=(decision=="save") or body.get("absent") is not (decision in ("absent","all_absent")):
                raise ValueError("请明确确认目标存在或不存在")
            if decision in ("accept_predictions","accept_frame"):
                if not results:
                    raise ValueError("仅检测结果可确认预标")
                labels=[k for k in CLASSES if votes[key].get(k,{}).get("present") is None]
                if not labels:
                    raise ValueError("本帧已复核")
                for name in labels:
                    validate(row["candidate"][name],row)
            elif decision=="all_absent":
                if any(v["present"] is not None for v in votes[key].values()):
                    raise ValueError("此帧已有标注，请逐类处理")
                labels=CLASSES
            elif label in CLASSES:labels=[label]
            else:raise ValueError("类别错误")
            for name in labels:
                rev=(body.get("revisions") or {}).get(name,0) if decision in ("all_absent","accept_predictions","accept_frame") else body.get("revision")
                if type(rev)!=int or rev!=votes[key].get(name,{}).get("revision",0):
                    raise ValueError("标注已更新，请刷新后再操作")
                payload=None if decision=="withdraw" else boxes
                if decision=="accept_predictions":
                    payload=row["candidate"][name]
                if decision in ("accept_frame","with_target","without_target"):
                    payload=dict(present=bool(row["candidate"][name]) if decision=="accept_frame" else decision=="with_target")
                cur=db.execute("INSERT INTO votes(seal,sha,label,boxes,created) VALUES(?,?,?,?,?)",
                               (owner[key],key,name,json.dumps(payload),time.time()))
                revision=cur.lastrowid
                if results:
                    db.execute("INSERT INTO assisted VALUES(?)",(revision,))
                votes[key][name]=decode_vote(revision,payload)
        assisted={r[0] for r in db.execute("SELECT revision FROM assisted")}
    def count(r):
        return sum(v["present"] is not None for v in votes[r["sha256"]].values())
    progress={s:dict(total=sum(r["split"]==s for r in items),
                     done=sum(r["split"]==s and count(r)==3 for r in items)) for s in SPLITS}
    progress["results"]=dict(total=len(detected),done=sum(count(r)==3 for r in detected))
    labels={k:sum(bool(r["candidate"][k]) for r in detected) for k in CLASSES}
    page_rows=[dict(sha256=r["sha256"],width=r["width"],height=r["height"],hits=[],
                    path=f"帧 {n+1}",box_feedback=votes[r["sha256"]],marked=count(r))
               for n,r in enumerate(rows) if start<=n<start+SIZE]
    if results:
        for item,r in zip(page_rows,rows[start:start+SIZE]):
            item.update(seal=owner[r["sha256"]],predictions=r["candidate"],batch=r["split"])
            item["hits"]=[dict(label=k,box=[x*r["width"],y*r["height"],u*r["width"],v*r["height"]])
                          for k in CLASSES for x,y,u,v in r["candidate"][k]]
    return dict(id=BATCH,state="validation",seal=seal,split=split,progress=progress,
                categories=labels if results else {},
                assisted=any(v["revision"] in assisted for r in rows for v in votes[r["sha256"]].values()),
                next_pending=next((i for i,r in enumerate(rows) if count(r)<3),None),
                config=dict(mode="object",labels=CLASSES,validation_only=True),
                matched=len(rows),filtered=len(rows),rows=page_rows,
                metrics=score(rows,votes) if not results and progress[split]["done"]==len(rows) else None)


def endpoint(handler,query,post=False):
    try:
        if query.get("road_review")!=[BATCH]:raise ValueError("未知复核批次")
        if post:
            if int(handler.headers.get("Content-Length") or 0)>100000:
                raise ValueError("标注请求过大")
            body=handler._body()
            job=review(body["split"],body["page"],body,body.get("category",""))
        elif "image" in query:
            from PIL import Image
            seal=query.get("seal",[""])[0]
            items=batches().get(seal,[])
            row=next((r for r in items if r["sha256"]==query["image"][0]),None)
            if not row or query.get("seal")!=[seal]:raise ValueError("样本已变化")
            data=image(row)
            if "thumb" in query:
                im=Image.open(io.BytesIO(data))
                im.thumbnail((480,320))
                stream=io.BytesIO()
                im.save(stream,"JPEG",quality=88)
                data=stream.getvalue()
            handler.send_response(200)
            handler.send_header("Content-Type","image/jpeg")
            handler.send_header("Cache-Control","private, max-age=3600")
            handler.send_header("Content-Length",str(len(data)))
            handler.end_headers()
            return handler.wfile.write(data)
        else:
            job=review(query.get("split",["independent"])[0],int(query.get("page",["1"])[0]),
                       category=query.get("category",[""])[0])
        return handler._send(200,dict(ok=True,job=job))
    except (BrokenPipeError,ConnectionResetError):
        return
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error,AttributeError) as exc:
        return handler._send(400,dict(ok=False,error=str(exc)[:180]))
