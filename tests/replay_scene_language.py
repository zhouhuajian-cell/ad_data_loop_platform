"""Read-only replay from disjoint project manifests. No labels, frames or GPU inference."""
import argparse
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
import subprocess
import sys


def main():
    ap=argparse.ArgumentParser()
    for arg in ("tools","source","dev","independent","sealed"):
        ap.add_argument(arg,type=Path)
    ap.add_argument("--baseline",type=Path)
    args=ap.parse_args()
    sys.path.insert(0,str(args.tools.resolve()))
    import scene_mining as m
    from clip_calibration import FROZEN,digest
    from perception_scenarios import TITLES
    sealed=json.loads(args.sealed.read_bytes())
    assert digest(sealed)==FROZEN
    protected={v for r in sealed["rows"] for v in [r["uid"],r["video"],*r["frames"]] if v}
    queries={v:dict(code=k) for k,v in TITLES.items()}
    queries.update({"减速带":dict(code="speed_bump"),"摩托车":dict(classes=["motorcycle"],max_gap=1),
                    "自行车":dict(classes=["bicycle"],max_gap=1),"行人":dict(classes=["person"],max_gap=1),
                    "夜间摩托车":dict(classes=["motorcycle"],max_gap=1,time="夜晚")})
    report={}
    if args.baseline:
        import perception_engine as engine
        plans={q:engine.plan_scene(q) for q in queries}
    seen=set()
    with closing(sqlite3.connect(args.source.resolve().as_uri()+"?mode=ro",uri=True)) as source:
        source.row_factory=sqlite3.Row
        for name,path in (("dev",args.dev),("independent",args.independent)):
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as ids:
                uids=ids.execute("SELECT uid FROM clips ORDER BY uid").fetchall()
            outputs={q:[] for q in queries}
            bucket=set()
            projects=set()
            samples=[]
            for uid, in uids:
                row=source.execute("""SELECT c.id,c.src_hash,c.video,c.project,e.policy,e.evidence,e.context,e.confirmed,d.payload
                    FROM clips c JOIN evidence_records e USING(id) JOIN detail d USING(id)
                    WHERE c.active=1 AND c.src_hash=e.source_hash AND c.id=?""",(uid,)).fetchone()
                if not row:
                    raise ValueError("missing evidence")
                if uid in protected or digest(row["video"]) in protected:
                    continue
                clip=m._record(row)
                keys={uid,digest(clip["group"]),*[f.get("source_sha256") for f in clip["frames"]]}-{None,""}
                if keys & protected:
                    continue
                if keys & seen:
                    raise ValueError("overlapping sources")
                bucket.update(keys)
                projects.add(clip["project"])
                samples.append([uid,clip["revision"]])
                for q,rule in queries.items():
                    if args.baseline:
                        events=engine.language_events(clip,plans[q])
                        for e in events:
                            e.pop("query")
                            e.pop("branch")
                    else:
                        events=m.mine_events(clip,rule)
                    outputs[q].append(events)
            if not samples:
                raise ValueError("empty evaluation")
            seen.update(bucket)
            report[name]=dict(projects=sorted(projects),total=len(uids),examined=len(samples),
                excluded=len(uids)-len(samples),cohort=digest(samples),queries={
                    q:dict(matches=sum(map(bool,results)),events=sum(map(len,results)),sha256=digest(results))
                    for q,results in outputs.items()})
    if set(report["dev"]["projects"]) & set(report["independent"]["projects"]):
        raise ValueError("projects overlap")
    if args.baseline:
        command=[sys.executable,"-B",__file__,str(args.baseline),str(args.source),str(args.dev),
                 str(args.independent),str(args.sealed)]
        baseline=json.loads(subprocess.check_output(command,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")))
        if report!=baseline:
            raise ValueError("output or cohort differs: "+str([(n,q) for n in report for q in queries
                if report[n]["queries"][q]!=baseline[n]["queries"][q]]))
        report.update(parity=True,release_eligible=False,truth="none",release=engine.core.RELEASE)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
