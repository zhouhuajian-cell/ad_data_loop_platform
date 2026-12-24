"""Offline entry point. Reads Clip evidence without changing the source database."""
import argparse
import json
import zlib
from pathlib import Path
import sqlite3
from contextlib import closing
import perception_engine as engine
from scene_mining import _revision
from perception_validation import digest


def project_native(record, source):
    """Accept only unambiguous, temporally consistent camera to LiDAR matches."""
    import cv2
    import numpy as np
    from PIL import Image
    from clip_lidar_evidence import read_lidar_evidence
    from scene_mining import _motion
    sensors=read_lidar_evidence(source,include_vulnerable=True)["frames"]
    times=record.get("times")
    if not times or len(sensors)!=len(record["frames"]) or len(sensors)!=len(times):
        raise ValueError("incomplete sensor timeline")
    associations={}
    for i,s in enumerate(sensors):
        if s["timestamp"]!=times[i] or Path(s["image"])!=Path(record["frames"][i]["path"]).resolve():
            raise ValueError("unaligned sensor record")
        objects=[o for o in s["vehicles"]+s["vulnerable"] if o["track_id"] and o["points"]>=5
                 and 0<o["position"][0]<=250]
        if not objects:
            continue
        cal=s["calibration"]
        pts=np.asarray([o["position"] for o in objects],np.float64)
        rv,tv=np.asarray(cal["rvec"]),np.asarray(cal["tvec"])
        uv=cv2.projectPoints(pts,rv,tv,np.asarray(cal["K"]).reshape(3,3),
                             np.asarray(cal["distortion"]))[0].reshape(-1,2)
        z=(pts@cv2.Rodrigues(rv)[0].T+tv)[:,2]
        with Image.open(s["image"]) as im:
            uv/=im.size
        proposals=[]
        for tid,track in enumerate(record["tracks"]):
            for d in track:
                if d["frame"]!=i:
                    continue
                group={"person":"Pedestrian","bicycle":"Rider","motorcycle":"Rider",
                       "car":"Vehicle","truck":"Vehicle","bus":"Vehicle"}.get(d.get("raw_label"))
                l,t,r,b=d["box"]
                matches=[j for j,(x,y) in enumerate(uv) if objects[j]["group"]==group and z[j]>.5
                         and l<=x<=r and t<=y<=b]
                if len(matches)==1:
                    proposals.append((tid,matches[0]))
        for tid,j in proposals:
            if sum(k==j for _,k in proposals)==1:
                associations[tid,i]=(objects[j],float(z[j]))
    count=0
    for tid,track in enumerate(record["tracks"]):
        depth,pos={},{}
        ids={associations[tid,d["frame"]][0]["track_id"] for d in track if (tid,d["frame"]) in associations}
        if len(ids)!=1:
            continue
        for d in track:
            i=d["frame"]
            if (tid,i) not in associations:
                continue
            obj,z=associations[tid,i]
            k=(i,d["raw_label"],tuple(d["box"]))
            depth[k]=z
            pos[k]=obj["position"][:2]
            d["native_track"]=obj["track_id"]
            count+=1
        _motion(track,times,depth,pos)
    record["native_projection"]=dict(version="native-centers-1",matches=count,
        revisions=digest([[s["lidar_revision"],s["annotation_revision"]] for s in sensors]))
    return count


def enrich(index,source,project,limit):
    from scene_mining import _pack
    if not project:
        raise ValueError("specify a sensor project")
    samples=matches=0
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as db,index.db:
        for uid, in index.db.execute("SELECT uid FROM clips WHERE project=? ORDER BY uid LIMIT ?",
                                    (project,limit or -1)).fetchall():
            rec=index.get(uid)
            current(source,[dict(rec,evidence_revision=rec["revision"])])
            item=json.loads(zlib.decompress(db.execute("SELECT payload FROM detail WHERE id=?",(uid,)).fetchone()[0]))
            if not item.get("native_sensor"):
                continue
            if rec.get("native_projection"):
                continue
            matches+=project_native(rec,item)
            index.db.execute("UPDATE clips SET payload=? WHERE uid=?",(_pack(rec),uid))
            samples+=1
    return dict(clips=samples,aligned=matches)


def visual_encoder():
    if not engine.core.service_endpoint():
        raise RuntimeError("start an isolated, version-matched perception service")
    model=engine.ObjectEncoder({})
    return model,engine.core.SIGLIP+"@"+engine.core.release_id()


def embed_frames(model,frames):
    from clip_evidence import read_matching_frame
    from PIL import Image
    return model.features([Image.fromarray(read_matching_frame(f)[:,:,::-1]) for f in frames]).cpu().numpy()


def visual_queries(model,texts,images):
    import torch
    from PIL import Image
    queries=[]
    if texts:
        token=model.proc(text=texts,padding="max_length",return_tensors="pt")
        with torch.inference_mode():
            queries.extend(model.model.get_text_features(**{k:v.to(model.device) for k,v in token.items()}).float().cpu().numpy())
    for path in images:
        with Image.open(path) as im:
            queries.append(model.features([im.convert("RGB")])[0].cpu().numpy())
    if not queries:
        raise ValueError("supply text or example images")
    return queries


def current(source,events):
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        for event in events:
            row=db.execute("""SELECT e.evidence,e.context,e.confirmed FROM clips c
              JOIN evidence_records e USING(id) WHERE c.active=1 AND c.id=? AND
              c.src_hash=? AND e.source_hash=c.src_hash""",(event["uid"],event["source_hash"])).fetchone()
            if row is None or _revision(row)!=event["evidence_revision"]:
                raise ValueError("source or evidence changed; refresh the index")
    return events


def temporal_scores(events,folder,source):
    """Apply only matching, sealed GRU weights. Do not use scores as labels."""
    import torch
    import incremental_models
    from incremental_training import checkpoint,example,fingerprint
    from perception_validation import read_json
    identity=read_json(folder/"identity.json")
    summary=read_json(folder/"summary.json")
    profile=identity["profile"]
    if (profile["family"]!="temporal" or identity!=fingerprint(profile)
            or folder.name!=summary["id"] or digest(identity)!=summary["scope"]
            or summary["artifact_id"]!=digest([summary["scope"],summary["id"],summary["checkpoint_sha256"]])
            or any(e["code"]!=profile["label"] for e in events)):
        raise ValueError("temporal release or scenario mismatch")
    if source.name!="clips.db":
        raise ValueError("expected Clip database")
    model=incremental_models.create(profile,"cpu")
    checkpoint(model,folder,summary)
    model.net.eval()
    with torch.no_grad():
        for e in events:
            data=example(dict(e,sha256=digest(e["frame_hashes"])),source.parent,
                         "sensors" if profile.get("sensors") else True)
            e.update(temporal_score=model.forward(data),temporal_artifact=summary["artifact_id"])
    return events


def run(args,index):
    if args.action=="native":
        return enrich(index,args.source,args.project,args.limit)
    if args.action=="sync":
        return index.sync(args.source,args.project,args.limit)
    if args.action=="embed":
        model,version=visual_encoder()
        n=index.embed(version,lambda f:embed_frames(model,f),args.stride or 5,args.limit,
                      interval=None if args.stride else args.interval)
        return dict(embedded=n,version=version,coverage=index.coverage(model=version))
    if args.action in ("review","temporal"):
        if not args.model or not args.events:
            raise ValueError("missing model or event manifest")
        payload=json.loads(args.events.read_bytes())
        rows=payload["events"]
        if payload["events_sha256"]!=digest(rows) or payload["index_version"]!=index.version:
            raise ValueError("event manifest changed")
        rows=current(args.source,rows[:args.limit or 10])
        if not rows:
            return dict(events=[])
        if args.action=="temporal":
            return dict(events=temporal_scores(rows,args.model,args.source))
        if not args.description:
            raise ValueError("missing event description")
        judge=engine.MultiFrameJudge(args.model)
        reviewed=[]
        for row in rows:
            try:
                result=engine.review_event(index,row,judge,args.description)
                try:
                    result["form"]=engine.feedback_request(result)
                except ValueError:
                    pass
            except (OSError,ValueError) as exc:
                result=dict(row,vote="unclear",reason=str(exc),status="review",training_eligible=False)
            reviewed.append(result)
        return dict(events=engine.review_queue(reviewed,len(reviewed)) if reviewed else [],
                    model=judge.identity,description=args.description)
    limit=args.limit or 100
    if args.action=="visual":
        model,version=visual_encoder()
        queries=visual_queries(model,args.text,args.image)
        events=list(index.visual_search(version,queries,args.description or "visual",limit*4))
        if args.project:
            events=[e for e in events if index.get(e["uid"])["project"]==args.project]
        for e in events:
            e["visibility"]=e["similarity"]
    else:
        events=list(index.search(json.loads(args.rule),args.project))
    vectors={}
    if args.dedup_model:
        for key in {e["key_sha"] for e in events if e["key_sha"]}:
            row=index.db.execute("SELECT vec FROM vectors WHERE model=? AND sha=?",(args.dedup_model,key)).fetchone()
            if row:
                import numpy as np
                vectors[key]=np.frombuffer(row[0],np.float32)
    if args.complete_only:
        events=[e for e in events if e["complete"]]
    selected=engine.select_events(events,limit,vectors,quotas=json.loads(args.quotas) if args.quotas else None)
    coverage=(index.coverage(model=version,project=args.project) if args.action=="visual"
              else index.coverage(rule=json.loads(args.rule),project=args.project))
    return dict(candidates=len(events),events=current(args.source,selected),vector_keys=len(vectors),coverage=coverage)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["sync","native","query","embed","visual","review","temporal"])
    parser.add_argument("index",type=Path)
    parser.add_argument("--source",type=Path,default=Path("/data/avsynth/state/clip_flow/clips.db"))
    parser.add_argument("--limit",type=int)
    sampling=parser.add_mutually_exclusive_group()
    sampling.add_argument("--stride",type=int)
    sampling.add_argument("--interval",type=float,default=.5)
    parser.add_argument("--project")
    parser.add_argument("--rule")
    parser.add_argument("--quotas")
    parser.add_argument("--complete-only",action="store_true")
    parser.add_argument("--dedup-model")
    parser.add_argument("--text",action="append",default=[])
    parser.add_argument("--image",action="append",type=Path,default=[])
    parser.add_argument("--description")
    parser.add_argument("--model",type=Path)
    parser.add_argument("--events",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.stride is not None and args.stride<1:
        parser.error("stride must be positive")
    if args.index.resolve()==args.source.resolve() or (args.limit is not None and args.limit<1):
        parser.error("invalid index or limit")
    if args.action=="query" and not args.rule:
        parser.error("missing --rule")
    if args.output and args.output.exists():
        parser.error("choose a fresh output file")
    with closing(engine.SceneIndex(args.index)) as index:
        result=run(args,index)
        result.update(index_version=index.version,review_only=True)
        if "events" in result:
            # JSON persists integer frame indices as string keys. Seal that
            # representation so frame 10 and frame 2 sort identically on read.
            result["events"]=json.loads(json.dumps(result["events"],allow_nan=False))
            result["events_sha256"]=digest(result["events"])
    text=json.dumps(result,ensure_ascii=False,allow_nan=False)
    if args.output:
        with args.output.open("x",encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)


if __name__=="__main__":
    main()

