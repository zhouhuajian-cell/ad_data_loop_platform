"""Supplementary blind queues. Never assign truth from weak evidence."""
from collections import defaultdict,Counter
from contextlib import closing
from pathlib import Path
import argparse,csv,json,sqlite3,zlib
from perception_validation import digest,read_json
from scene_calibration import inventory,labels


def weighted_report(manifest,expected,scene,split,review_file,predicted):
    """Estimate within the sampled video pool only, never pool with random exposure."""
    if digest(manifest)!=expected:
        raise ValueError("enrichment manifest changed")
    rows=[r for r in manifest["samples"] if r["scene"]==scene and r["split"]==split]
    if not rows:
        raise ValueError("unknown split")
    truth=labels(rows,review_file)
    if len(truth)!=len(rows) or set(predicted)!=set(truth):
        raise ValueError("missing or duplicate clips")
    counts=Counter()
    sizes=Counter(r["tier"] for r in rows)
    for r in rows:
        uid=r["uid"]
        if (type(predicted[uid])!=int or predicted[uid] not in (0,1)
                or sizes[r["tier"]]!=r["sample_size"] or not 0<r["inclusion"]<=1
                or r["inclusion"]!=r["sample_size"]/r["stratum_size"]):
            raise ValueError("invalid prediction or stratum")
        counts[truth[uid],predicted[uid]]+=1/r["inclusion"]
    tp,fp,fn=counts[1,1],counts[0,1],counts[1,0]
    positive=sum(truth.values())
    return dict(scope="eligible_video_pool_only",positives=positive,negatives=len(rows)-positive,
                insufficient=positive<25 or len(rows)-positive<50,
                precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn),review_only=True)


def signals(frames):
    ped=warning=0
    for f in frames:
        objects=[o for o in f.get("objects",[]) if o.get("score",0)>=.15]
        people=[o for o in objects if o["label"]=="person"]
        cars=[o for o in objects if o["label"] in ("car","truck","bus")]
        if people and len(cars)>=2:
            ped=max(ped,1)
            for o in people:
                x=(o["box"][0]+o["box"][2])/2
                if any(c["box"][2]<=x for c in cars) and any(c["box"][0]>=x for c in cars):
                    ped=2
        if f.get("speed_bumps",{}).get("candidates"):
            warning=2
        elif any(s.get("label")=="warning" and s.get("score",0)>=.15 for s in f.get("signs",[])):
            warning=max(warning,1)
    return dict(pr_between_nearby_car=ped,speed_bump=warning)


def sample(pool,seed):
    bins=defaultdict(list)
    for r in pool:
        for scene,tier in r["signals"].items():
            bins[scene,r["split"],tier].append(r)
    out=[]
    for (scene,split,tier),rows in sorted(bins.items()):
        rows.sort(key=lambda r:digest([seed,scene,r["uid"]]))
        n=min(len(rows),[25,55,70][tier])
        for row in rows[:n]:
            out.append(dict(row,scene=scene,tier=tier,stratum_size=len(rows),sample_size=n,
                            inclusion=n/len(rows)))
    return out


def build(args):
    random=read_json(args.random)
    inventory(random,args.expected)
    sessions={r["session"] for r in random["rows"]}
    frames={h for r in random["rows"] for h in r["frames"]}
    videos={r["video"] for r in random["rows"]}
    for prior in args.exclude:
        with closing(sqlite3.connect(prior.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            for blob, in db.execute("select payload from clips"):
                clip=json.loads(zlib.decompress(blob))
                frames.update(f.get("source_sha256") for f in clip["frames"])
                videos.add(digest(clip["group"]))
                parents=Path(clip["group"]).parents
                if len(parents)>1:
                    sessions.add(digest(str(parents[1])))
    pool=[]
    with closing(sqlite3.connect(args.source.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        candidates=db.execute("""SELECT c.id,c.project,c.video,c.src_hash,c.n FROM clips c
           JOIN evidence_records e ON c.id=e.id AND c.src_hash=e.source_hash
           WHERE c.active=1 AND c.n>=25 AND c.project IN ('TH_2M','RU_compensate_2026','Oversea_南美')""").fetchall()
        for uid,project,path,src,n in sorted(candidates,key=lambda row:digest([args.seed,row[0]])):
            if not path or len(Path(path).parents)<2 or not src:
                continue
            session=digest(str(Path(path).parents[1]))
            video=digest(path)
            if video in videos or session in sessions:
                continue
            record=db.execute("SELECT evidence FROM evidence_records WHERE id=? AND source_hash=?",(uid,src)).fetchone()
            if not record:
                continue
            fs=json.loads(zlib.decompress(record[0]))["detection"]["frames"]
            keys=[f.get("source_sha256") for f in fs]
            if (len(fs)!=n or not all(keys) or len(set(keys))!=n or frames.intersection(keys)
                    or any(f["index"]!=i or not f["readable"] for i,f in enumerate(fs))):
                continue
            split=("calibration","test")[int(digest([args.seed,session]),16)%2]
            pool.append(dict(uid=uid,video=video,project=project,session=session,source_hash=src,
                             frames=keys,signals=signals(fs),split=split))
            videos.add(video)
            frames.update(keys)
    selected=sample(pool,args.seed)
    args.out.mkdir(parents=True,exist_ok=False)
    manifest=dict(seed=args.seed,random_sha=args.expected,population=len(pool),samples=selected)
    (args.out/"strata.json").write_text(json.dumps(manifest),encoding="utf8")
    for split in ("calibration","test"):
        with (args.out/(split+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.writer(f)
            w.writerow(["uid","scene","project","url","truth","reviewer","start_frame","end_frame"])
            for r in sorted(selected,key=lambda r:digest(r["uid"])):
                if r["split"]==split:
                    w.writerow([r["uid"],r["scene"],r["project"],
                                "http://10.2.248.34:8010/v2/cleaning?tab=clips&id="+r["uid"]+"&frame=0","","","",""])
    print(len(pool),digest(manifest),Counter((r["scene"],r["split"],r["tier"]) for r in selected))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for f in ("source","random","out"):
        cli.add_argument(f,type=Path)
    cli.add_argument("--expected",required=True)
    cli.add_argument("--exclude",nargs="+",type=Path,required=True)
    cli.add_argument("--seed",default="scene-rc3-supplement-01")
    build(cli.parse_args())

