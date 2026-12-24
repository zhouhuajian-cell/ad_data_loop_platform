"""Freeze complete clips without inferring labels from detection results."""
import argparse
import csv
import json
import sqlite3
import zlib
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from perception_validation import digest

SCENES=("back_truck","pr_between_nearby_car","speed_bump")
VERSION="scene-truth-1"


def freeze(source, prior, out, seed):
    videos=set()
    frames=set()
    sessions=set()
    for path in prior:
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            for blob, in db.execute("select payload from clips"):
                item=json.loads(zlib.decompress(blob))
                videos.add(item["group"])
                frames.update(f.get("source_sha256") for f in item["frames"])
                if item["project"] in ("RU_compensate_2026","TH_2M"):
                    sessions.add(str(Path(item["group"]).parents[1]))
    rows=[]
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        candidates=db.execute("""select c.id,c.project,c.video,c.src_hash,c.n from clips c
            join evidence_records e on c.id=e.id and e.source_hash=c.src_hash
            where c.active=1 and c.project in ('TH_2M','RU_compensate_2026') and c.n>=40""").fetchall()
        candidates.sort(key=lambda x:digest([seed,x[0]]))
        parts=defaultdict(list)
        for uid,project,video,src,n in candidates:
            if not video or video in videos or not src:
                continue
            session=str(Path(video).parents[1])
            if session in sessions:
                continue
            split="calibration" if int(digest([seed,session]),16)%3==0 else "test"
            k=50 if split=="calibration" else 100
            if len(parts[split])>=len(SCENES)*k:
                continue
            item=db.execute("""SELECT d.payload,e.evidence FROM detail d JOIN evidence_records e USING(id)
                             WHERE d.id=? AND e.source_hash=?""",(uid,src)).fetchone()
            if not item:
                continue
            info=json.loads(zlib.decompress(item[0]))
            ts=info.get("frame_timestamps") or []
            fs=json.loads(zlib.decompress(item[1]))["detection"]["frames"]
            hashes=[f.get("source_sha256") for f in fs]
            if (len(ts)!=n or len(fs)!=n or len(set(hashes))!=n or not all(hashes)
                    or frames.intersection(hashes) or any(not .01<=b-a<=.5 for a,b in zip(ts,ts[1:]))
                    or info.get("frame_paths")!=[f["path"] for f in fs]
                    or any(f["index"]!=i or not f["readable"] for i,f in enumerate(fs))):
                continue
            videos.add(video)
            frames.update(hashes)
            parts[split].append(dict(uid=uid,source_hash=src,video=digest(video),session=digest(session),
                                    project=project,frames=hashes,split=split,duration=round(ts[-1]-ts[0],3),
                                    scene=SCENES[len(parts[split])%len(SCENES)]))
    for name,n in (("calibration",50),("test",100)):
        if len(parts[name])!=len(SCENES)*n:
            raise ValueError("insufficient independent clips: "+str({k:len(v) for k,v in parts.items()}))
        rows.extend(parts[name])
    out.mkdir(exist_ok=False,parents=True)
    manifest=dict(version=VERSION,seed=seed,rows=rows)
    (out/"manifest.json").write_text(json.dumps(manifest),encoding="utf8")
    print("manifest",digest(manifest))
    for name,subset in parts.items():
        with (out/(name+".csv")).open("w",encoding="utf-8-sig",newline="") as file:
            writer=csv.writer(file)
            writer.writerow(["uid","scene","project","duration_s","url","truth","reviewer","start_frame","end_frame"])
            for r in subset:
                writer.writerow([r["uid"],r["scene"],r["project"],r["duration"],
                    "http://10.2.248.34:8010/v2/cleaning?tab=clips&id="+r["uid"]+"&frame=0","","","",""])
        print(name,len(subset),len({r["session"] for r in subset}),sum(len(r["frames"]) for r in subset))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("--exclude",type=Path,nargs="+",required=True)
    cli.add_argument("--seed",default="20261224-v55-01")
    args=cli.parse_args()
    freeze(args.source,args.exclude,args.out,args.seed)

