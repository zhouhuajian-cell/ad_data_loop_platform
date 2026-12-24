"""Blinded calibration on the original Clip player. No training or production tags."""
import csv
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import zlib
from contextlib import closing

BATCH="truck50"
MEMBERS="38a210d275786f8953fc3791130dec2e5947ba5abecd027e3081900e40b0a295"
FROZEN="1996ebccc6904adb683c880ded23d12f4679703fb640a5bd12033ba95a7593a0"
COLUMNS=["uid","scene","project","duration_s","url","truth","reviewer","start_frame","end_frame"]


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


TEST_MEMBERS="eef8c026a7b36e0ba5558c590d85dc5cb6b9b3bb59a744f726d2b57a2b9c82d7"


def cohort(batch):
    if batch==BATCH:
        return "calibration",50,MEMBERS
    if batch=="truck100":
        return "test",100,TEST_MEMBERS
    raise ValueError("未知复核批次")


def install(manifest, root, batch=BATCH):
    split,n,members=cohort(batch)
    if digest(manifest)!=FROZEN:
        raise ValueError("冻结清单不匹配")
    rows=[r for r in manifest["rows"] if r["scene"]=="back_truck" and r["split"]==split]
    if len(rows)!=n or len({r["uid"] for r in rows})!=n or digest(rows)!=members:
        raise ValueError("前方货车样本不完整")
    folder=Path(root)/"calibration"/batch
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    data=json.dumps(dict(frozen=FROZEN,rows=rows),sort_keys=True).encode()
    path=folder/"batch.json"
    if path.exists():
        if path.read_bytes()!=data:
            raise ValueError("已存在其他版本")
    else:
        with path.open("xb") as f:
            f.write(data)
    return digest(rows)


def checked(source,row):
    data=source.execute("""SELECT c.name,c.project,c.n,c.src_hash,e.evidence
        FROM clips c JOIN evidence_records e ON c.id=e.id AND c.src_hash=e.source_hash
        WHERE c.active=1 AND c.id=?""",(row["uid"],)).fetchone()
    if (not data or data[1]!=row["project"] or data[2]!=len(row["frames"]) or data[3]!=row["source_hash"]
            or [r["source_sha256"] for r in json.loads(zlib.decompress(data[4]))["detection"]["frames"]]!=row["frames"]):
        raise ValueError("片段来源或帧序列已变化，禁止覆盖标注")
    return data[0]


def validate(body,n):
    decision=body.get("decision")
    reviewer=body.get("reviewer")
    if (decision not in ("yes","no","skip","withdraw") or not isinstance(reviewer,str)
            or not reviewer.strip() or not reviewer.isprintable() or len(reviewer)>64
            or reviewer.strip()[0] in "=+-@"):
        raise ValueError("请填写复核人并选择有效结论")
    a,b=body.get("start"),body.get("end")
    if decision=="yes":
        if type(a)!=int or type(b)!=int or not 0<=a<=b<n:
            raise ValueError("请核对事件起止帧")
    else:
        a=b=None
    return decision,reviewer.strip(),a,b


def export_csv(folder,items,batch):
    with tempfile.NamedTemporaryFile(mode="w",dir=folder,encoding="utf-8-sig",newline="",delete=False) as f:
        writer=csv.writer(f)
        writer.writerow(COLUMNS)
        for r in items:
            writer.writerow([r["id"],"back_truck",r["project"],r["duration"],
                             "http://10.2.248.34:8010/v2/cleaning?tab=clips&review_batch="+batch+"&id="+r["id"],
                             {"yes":1,"no":0}.get(r["decision"],""),r["reviewer"],r["start_frame"],r["end_frame"]])
    os.replace(f.name,folder/"reviews.csv")


def handle(root,batch,body=None):
    _,_,members=cohort(batch)
    root=Path(root)
    folder=root/"calibration"/batch
    record=json.loads((folder/"batch.json").read_bytes())
    rows=record["rows"]
    if record["frozen"]!=FROZEN or digest(rows)!=members:
        raise ValueError("冻结批次已变化")
    with closing(sqlite3.connect((root/"clips.db").resolve().as_uri()+"?mode=ro",uri=True)) as source, \
         closing(sqlite3.connect(folder/"votes.sqlite3",timeout=10)) as db, db:
        db.row_factory=sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS votes(
            revision INTEGER PRIMARY KEY,uid TEXT NOT NULL,decision TEXT NOT NULL,reviewer TEXT NOT NULL,
            start_frame INTEGER,end_frame INTEGER,at REAL NOT NULL)""")
        db.execute("BEGIN IMMEDIATE" if body is not None else "BEGIN")
        votes={r["uid"]:dict(r) for r in db.execute(
            "SELECT * FROM votes WHERE revision IN (SELECT MAX(revision) FROM votes GROUP BY uid)")}
        if body is not None:
            uid=body.get("uid")
            row=next((x for x in rows if x["uid"]==uid),None)
            if not row or body.get("source_hash")!=row["source_hash"]:
                raise ValueError("片段不属于本批次或来源已变化")
            if type(body.get("revision"))!=int or votes.get(uid,{}).get("revision",0)!=body["revision"]:
                raise ValueError("标注已被修改，请刷新后重试")
            checked(source,row)
            values=validate(body,len(row["frames"]))
            rev=db.execute("INSERT INTO votes(uid,decision,reviewer,start_frame,end_frame,at) VALUES(?,?,?,?,?,?)",
                           (uid,*values,time.time())).lastrowid
            votes[uid]=dict(db.execute("SELECT * FROM votes WHERE revision=?",(rev,)).fetchone())
        items=[]
        for i,row in enumerate(rows,1):
            key=row["uid"]
            v=votes.get(key,{})
            items.append(dict(id=key,name=f'{i:02d} · {row["project"]}',project=row["project"],duration=row["duration"],
                source_hash=row["source_hash"],n=len(row["frames"]),revision=v.get("revision",0),
                decision=v.get("decision",""),reviewer=v.get("reviewer",""),
                start_frame=v.get("start_frame"),end_frame=v.get("end_frame"),tags={}))
        done=sum(r["decision"] in ("yes","no") for r in items)
        if body is not None:
            export_csv(folder,items,batch)
        return dict(ok=True,batch=batch,items=items,total=len(items),page_size=len(items),page=1,
                    done=done,skipped=sum(r["decision"]=="skip" for r in items))

