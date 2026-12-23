"""Collect explicit, reversible decisions. Delivery approval is not object truth."""
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time


def record(root, job, row, label, answer, revision, reason=""):
    if answer not in ("yes","no","") or not label or not isinstance(revision,int):
        raise ValueError("无效训练标注")
    path=Path(root)/"learning.sqlite3"
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS decisions(
            revision INTEGER PRIMARY KEY, job TEXT, sha TEXT, path TEXT, label TEXT,
            answer TEXT, reason TEXT, created REAL)""")
        db.execute("CREATE INDEX IF NOT EXISTS sample ON decisions(job,sha,label,revision)")
        db.execute("BEGIN IMMEDIATE")
        params=(job,row["sha256"],label)
        last=db.execute("SELECT max(revision) FROM decisions WHERE job=? AND sha=? AND label=?",params).fetchone()[0]
        if (last or 0)!=revision:
            raise ValueError("学习标注已变化，请刷新")
        db.execute("INSERT INTO decisions(job,sha,label,path,answer,reason,created) VALUES (?,?,?,?,?,?,?)",
                   (*params,row["path"],answer,str(reason)[:200],time.time()))


def decisions(root, job=None):
    path=Path(root)/"learning.sqlite3"
    if not path.is_file():
        return []
    query="""SELECT d.* FROM decisions d JOIN
        (SELECT max(revision) AS revision FROM decisions GROUP BY job,sha,label) a
        ON a.revision=d.revision"""
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        return [dict(r) for r in db.execute(query+(" WHERE d.job=?" if job else "")+
                                            " ORDER BY d.revision", (job,) if job else ())]


def collect(root, reserved=()):
    """Use current votes only. Never label a whole image negative from a rejected box."""
    root=Path(root)
    votes=defaultdict(lambda:defaultdict(set))
    paths={}
    hard=[]
    reserved=set(reserved)
    def add(job,sha,path,label,answer,kind):
        if sha in reserved or not (root/job/"config.json").is_file():
            return
        cfg=json.loads((root/job/"config.json").read_bytes())
        if cfg.get("validation_only") or cfg.get("paint_trial") or cfg.get("target"):
            return
        paths[sha]=path
        if kind!="box" or answer:
            votes[sha][label].add(answer)
        if kind=="miss" or not answer:
            hard.append(dict(sha256=sha,job=job,label=label,
                             kind="miss" if answer else "rejected_box" if kind=="box" else "negative"))
    for r in decisions(root):
        if r["answer"]:
            add(r["job"],r["sha"],r["path"],r["label"],int(r["answer"]=="yes"),"frame")
    tags=root/"frame-tags.sqlite3"
    if tags.is_file():
        with closing(sqlite3.connect(tags.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            for job,sha,path,label,slot,answer in db.execute("""
                SELECT e.job,f.sha,f.path,e.label,e.slot,e.decision
                FROM tag_evidence e JOIN frames f ON f.id=e.frame
                WHERE e.decision IN ('yes','no') AND e.revision>0 ORDER BY e.revision"""):
                add(job,sha,path,label,int(answer=="yes"),"miss" if slot<0 else "box")
    rows=[]
    for sha in sorted(votes):
        path=paths[sha]
        truth={}
        for label,values in sorted(votes[sha].items()):
            if len(values)>1:
                hard.append(dict(sha256=sha,label=label,kind="conflict"))
            else:
                truth[label]=next(iter(values))
        if truth:
            group=path.split("/.ad-ref-v1/")[0] if "/.ad-ref-v1/" in path else str(Path(path).parent)
            rows.append(dict(sha256=sha,path=path,truth=truth,group=group,split="train",origin="human"))
    return rows,hard
