"""Per-frame leases, per-box decisions. Stored human labels outrank triage, never rewrite it."""
import hashlib
import json
import re
import sqlite3
import time
from contextlib import closing

TTL=480
FILE="tsr-human.sqlite3"


def db(folder):
    conn=sqlite3.connect(folder/FILE,timeout=15)
    conn.row_factory=sqlite3.Row
    return conn


def prepare(folder, rows, names, triage):
    """Index one immutable result set once. No locking the main scanner."""
    with closing(db(folder)) as c,c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS info(k TEXT PRIMARY KEY,v TEXT);
        CREATE TABLE IF NOT EXISTS work(sha TEXT PRIMARY KEY,data TEXT,priority INTEGER,
            owner TEXT,until REAL DEFAULT 0,rev INTEGER DEFAULT 0,done INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS queue ON work(done,priority);
        CREATE INDEX IF NOT EXISTS session ON work(owner);
        CREATE TABLE IF NOT EXISTS votes(sha TEXT,idx INTEGER,answer TEXT,code TEXT,
            actor TEXT,session TEXT,revision INTEGER,updated REAL,PRIMARY KEY(sha,idx));
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, sha TEXT,idx INTEGER,
            answer TEXT,code TEXT,actor TEXT,session TEXT,revision INTEGER,updated REAL);
        CREATE INDEX IF NOT EXISTS history ON events(session,id);
        """)
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM info WHERE k='size'").fetchone():
            raise ValueError("标注批次已冻结")
        if len(names)!=35 or not rows:
            raise ValueError("缺少分类或帧")
        total=0
        for row in rows:
            sha=row["sha256"]
            hits=row["hits"]
            token=sha+":"+hashlib.sha256(json.dumps([h["box"] for h in hits],separators=(",",":")).encode()).hexdigest()
            groups=triage["groups"][token]
            if len(groups)!=len(hits) or not hits:
                raise ValueError("候选与分组不匹配")
            items=[dict(box=h.get("review_box",h["box"]),label=h["fine_code"],
                        score=h["fine_score"],group=g) for h,g in zip(hits,groups)]
            if any(h["label"] not in names for h in items):
                raise ValueError("未知类别")
            payload=dict(sha=sha,path=row["path"],width=row["width"],height=row["height"],items=items)
            # Surface uncertain boxes early, interleave captures independent of detection order.
            priority=0 if any(g in ("unclear","back_suspect") for g in groups) else 1 if any(g!="front" for g in groups) else 2
            c.execute("INSERT INTO work(sha,data,priority) VALUES(?,?,?)",
                      (sha,json.dumps(payload),priority*100000000+int(sha[:6],16)))
            total+=len(items)
        c.executemany("INSERT INTO info VALUES(?,?)",[("size",str(len(rows))),("boxes",str(total)),
                          ("classes",json.dumps(names)),("job",folder.name)])


def command(folder,body):
    if not (folder/FILE).is_file():
        raise ValueError("标注批次尚未就绪")
    token=body.get("session","")
    actor=str(body.get("actor","")).strip()
    if not re.fullmatch("[a-f0-9]{32}",token) or not actor or len(actor)>32 or not actor.isprintable():
        raise ValueError("请填写标注人")
    op=body.get("op")
    if op not in ("next","save","undo","leave","renew"):
        raise ValueError("未知标注操作")
    with closing(db(folder)) as c,c:
        c.execute("BEGIN IMMEDIATE")
        now=time.time()
        info=dict(c.execute("SELECT k,v FROM info").fetchall())
        if info.get("job")!=folder.name:
            raise ValueError("批次发生变化")
        classes=json.loads(info["classes"])
        if op=="leave":
            c.execute("UPDATE work SET owner=NULL,until=0 WHERE owner=?",(token,))
            return {}
        if op=="renew":
            return dict(renewed=bool(c.execute("UPDATE work SET until=? WHERE owner=? AND sha=? AND until>?",
                        (now+TTL,token,body.get("sha"),now)).rowcount))
        if op=="save":
            rec=c.execute("SELECT * FROM work WHERE sha=?",(body.get("sha"),)).fetchone()
            if not rec or rec["owner"]!=token or rec["until"]<=now or rec["rev"]!=body.get("rev"):
                raise ValueError("任务已转交或保存成功，请重新加载")
            sha=rec["sha"]
            n=len(json.loads(rec["data"])["items"])
            edits=body["edits"]
            if not isinstance(edits,list) or not edits or len(edits)>n:
                raise ValueError("请选择检测框")
            rev=rec["rev"]+1
            existing={r[0] for r in c.execute("SELECT idx FROM votes WHERE sha=?",(sha,))}
            changed=set()
            for item in edits:
                i=item["index"]
                answer=item["answer"]
                code=item.get("code","")
                if (type(i)!=int or i in changed or i in existing or not 0<=i<n or answer not in ("front","back","reject","unsure")
                        or (answer=="front" and code not in classes) or (answer!="front" and code)):
                    raise ValueError("无效类别或检测框")
                changed.add(i)
                args=(sha,i,answer,code,actor,token,rev,now)
                c.execute("INSERT INTO events(sha,idx,answer,code,actor,session,revision,updated) VALUES(?,?,?,?,?,?,?,?)",args)
                c.execute("INSERT OR REPLACE INTO votes VALUES(?,?,?,?,?,?,?,?)",args)
            done=c.execute("SELECT COUNT(*) FROM votes WHERE sha=?",(sha,)).fetchone()[0]==n
            c.execute("UPDATE work SET rev=?,done=?,owner=?,until=? WHERE sha=?",
                      (rev,int(done),None if done else token,0 if done else now+TTL,sha))
        if op=="undo":
            last=c.execute("SELECT v.sha,v.revision,w.owner,w.until,w.rev FROM votes v JOIN work w USING(sha) "
                           "WHERE v.session=? AND v.actor=? ORDER BY v.updated DESC LIMIT 1",(token,actor)).fetchone()
            if not last or (last["owner"] not in (None,token) and last["until"]>now):
                raise ValueError("没有可以撤销的操作")
            sha=last["sha"]
            c.execute("UPDATE work SET owner=NULL,until=0 WHERE owner=?",(token,))
            undo=list(c.execute("SELECT * FROM votes WHERE sha=? AND session=? AND revision=?",
                                (sha,token,last["revision"])))
            for v in undo:
                i=v["idx"]
                c.execute("DELETE FROM votes WHERE sha=? AND idx=?",(sha,i))
                c.execute("INSERT INTO events(sha,idx,answer,code,actor,session,revision,updated) VALUES(?,?,?,?,?,?,?,?)",
                          (sha,i,"undo","",actor,token,last["rev"]+1,now))
            c.execute("UPDATE work SET done=0,rev=rev+1,owner=?,until=? WHERE sha=?",(token,now+TTL,sha))
        rec=c.execute("SELECT * FROM work WHERE owner=? AND done=0",(token,)).fetchone()
        if not rec:
            rec=c.execute("SELECT * FROM work WHERE done=0 AND until<=? ORDER BY priority LIMIT 1",(now,)).fetchone()
        frame=None
        if rec:
            sha=rec["sha"]
            c.execute("UPDATE work SET owner=?,until=? WHERE sha=?",(token,now+TTL,sha))
            frame=json.loads(rec["data"])
            frame.pop("path")
            frame["rev"]=rec["rev"]
            frame["votes"]={v["idx"]:dict(answer=v["answer"],code=v["code"])
                            for v in c.execute("SELECT * FROM votes WHERE sha=?",(sha,))}
        done=c.execute("SELECT count(*) FROM work WHERE done=1").fetchone()[0]
        total,mine,unsure=c.execute("SELECT COUNT(*),SUM(actor=?),SUM(answer='unsure') FROM votes",(actor,)).fetchone()
        return dict(frame=frame,classes=classes,progress=dict(done=done,frames=int(info["size"]),mine=mine or 0,
                    reviewed=total,boxes=int(info["boxes"]),unsure=unsure or 0))


def export_labels(handler,folder):
    if not (folder/FILE).is_file():
        raise ValueError("标注批次未就绪")
    with closing(db(folder)) as c:
        if dict(c.execute("SELECT k,v FROM info").fetchall()).get("job")!=folder.name:
            raise ValueError("批次发生变化")
        handler.send_response(200)
        handler.send_header("Content-Type","application/x-ndjson")
        handler.send_header("Content-Disposition",'attachment; filename="tsr-human-'+folder.name+'.jsonl"')
        handler.send_header("Cache-Control","no-store")
        handler.send_header("Connection","close")
        handler.end_headers()
        handler.close_connection=True
        for vote in c.execute("SELECT v.sha,idx,answer,code,actor,updated,revision,data FROM votes v JOIN work USING(sha) ORDER BY v.sha,idx"):
            row=dict(vote)
            source=json.loads(row.pop("data"))
            item=source["items"][row["idx"]]
            row.update(job=folder.name,path=source["path"],box=item["box"],prediction=item["label"],
                       simulation_code="Other" if row["answer"]=="back" else None)
            handler.wfile.write((json.dumps(row,ensure_ascii=False)+"\n").encode())


def image(handler,screen,folder,sha):
    if not (folder/FILE).is_file() or not re.fullmatch("[a-f0-9]{64}",sha):
        raise ValueError("无效原图")
    with closing(db(folder)) as c:
        result=c.execute("SELECT data FROM work WHERE sha=?",(sha,)).fetchone()
    if not result:
        raise ValueError("原图不在本批次")
    record=json.loads(result["data"])
    raw=screen.verified_source(dict(path=record["path"],sha256=sha))
    handler.send_response(200)
    handler.send_header("Content-Type","image/jpeg")
    handler.send_header("Content-Length",str(len(raw)))
    handler.send_header("Cache-Control","private, max-age=3600")
    handler.end_headers()
    handler.wfile.write(raw)
