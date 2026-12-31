"""Versioned, rebuildable Clip evidence index. All outputs require review."""
import hashlib
import json
import math
import os
import sqlite3
import zlib
from collections import defaultdict, Counter
from contextlib import closing
from pathlib import Path

import numpy as np
if __package__:
    from . import perception_scenarios as scenarios
else:
    import perception_scenarios as scenarios

VERSION = "scene-index-1.0-rc4"


def _unit(vector):
    a = np.asarray(vector, dtype=np.float32)
    if a.ndim != 1 or not np.isfinite(a).all() or not np.linalg.norm(a) > 0:
        raise ValueError("invalid embedding")
    return a/np.linalg.norm(a)


def _positions(context):
    lidar = context.get("lidar_events") or {}
    depth = scenarios._observations(context)
    positions = {}
    for r in lidar.get("camera_object_ranges", []):
        k = (r["frame"], r["label"], tuple(r["box"]))
        xy = r.get("body_xy_m")
        if k in depth and xy and len(xy)==2 and all(math.isfinite(v) for v in xy):
            positions[k] = xy
    return depth, positions


def _motion(track, times, depth, positions, max_gap=0):
    previous = None
    for det in track:
        i = det["frame"]
        key = (i,det.get("raw_label",det["label"]),tuple(det["box"]))
        if key in depth:
            det["range_m"] = depth[key]
        if key not in positions:
            continue
        x,y = positions[key]
        det.update(x_m=x,y_m=y)
        if previous and times and 1<=i-previous["frame"]<=max_gap+1:
            dt = times[i]-times[previous["frame"]]
            if .01 <= dt <= 1:
                vx = (x-previous["x_m"])/dt
                vy = (y-previous["y_m"])/dt
                det.update(relative_vx=vx,relative_vy=vy)
                if x>0 and vx<-.5:
                    det["longitudinal_ttc_s"] = x/-vx
        previous = det


def _runs(track,max_gap=0,blocked=()):
    run = []
    for item in track:
        if run and (not 1<=item["frame"]-run[-1]["frame"]<=max_gap+1 or
                    any(i in blocked for i in range(run[-1]["frame"]+1,item["frame"]))):
            yield run
            run = []
        run.append(item)
    if run:
        yield run


def _event(clip, code, indices, tids, needs, before, after):
    frames = clip["frames"]
    start,end = min(indices),max(indices)
    stamps = clip.get("times")
    a,b = start,end
    if stamps:
        while a>0 and stamps[a]>stamps[start]-before:
            a -= 1
        while b+1<len(stamps) and stamps[b]<stamps[end]+after:
            b += 1
    complete = bool(stamps and stamps[start]-stamps[a]>=before and stamps[b]-stamps[end]>=after
                    and all(f.get("readable") for f in frames[a:b+1])
                    and all(t-s<=1 for s,t in zip(stamps[a:b],stamps[a+1:b+1])))
    marks = defaultdict(list)
    for tid in tids:
        for d in clip["tracks"][tid]:
            if a<=d["frame"]<=b:
                marks[d["frame"]].append(dict(track=tid,box=d["box"],score=d.get("score",0)))
    def visibility(i):
        return max((m["score"]*math.sqrt((m["box"][2]-m["box"][0])*(m["box"][3]-m["box"][1]))
                    for m in marks.get(i,[])),default=0.)
    key = max(indices,key=visibility)
    strength = visibility(key)
    return dict(uid=clip["uid"],group=clip["group"],source_hash=clip["source_hash"],
                evidence_revision=clip["revision"],code=code,tracks=tids,trigger=[start,end],observed_frames=list(indices),
                start=a,end=b,keyframe=key,complete=complete,visibility=strength,
                difficulty="hard" if strength<.06 else "medium" if strength<.18 else "easy",
                marks=dict(marks),status="review",training_eligible=False,needs=needs,
                frame_hashes=[f.get("source_sha256") for f in frames[a:b+1]],
                key_sha=frames[key].get("source_sha256"),tags=clip["tags"])


def mine_events(clip, rule):
    """One review candidate per contiguous run. Metric predicates never use pixels."""
    rule = dict(rule)
    pre,post = rule.pop("pre_s",3),rule.pop("post_s",3)
    if not all(type(v) in (int,float) and 0<=v<=60 for v in (pre,post)):
        raise ValueError("invalid context window")
    result=[]
    def emit(code, indices, tids, needs):
        result.append(_event(clip,code,indices,tids,needs,pre,post))
    code = rule.pop("code","custom")
    for field in ("time","weather","scene"):
        if field in rule and rule.pop(field) not in (clip["tags"].get(field) or []):
            return []
    if code=="back_truck":
        if rule:
            raise ValueError("unexpected preset keys")
        if __package__:
            from .scene_truck import truck_event
        else:
            from scene_truck import truck_event
        return truck_event(clip,pre,post)
    if code in scenarios.TITLES:
        if rule:
            raise ValueError("unexpected preset keys")
        for hit in clip["presets"]:
            if hit["code"]==code:
                emit(code,hit["frames"],hit["tracks"],hit["needs"])
        return result
    if code=="speed_bump":
        rule.setdefault("classes",["speed_bump"])
        rule.setdefault("frames",1)
    elif code!="custom":
        raise ValueError("unknown scene")
    gap=rule.pop("max_gap",0)
    if type(gap)!=int or not 0<=gap<=5:
        raise ValueError("max_gap must be 0 to 5")
    allowed={"classes","frames","min_m","max_m","ego_half_width_m","lateral_speed_mps",
             "ttc_s","min_seconds","rider","lane_id","count","ahead_of","corridor"}
    if set(rule)-allowed:
        raise ValueError("unknown scene rule")
    metric={"ego_half_width_m","lateral_speed_mps","ttc_s","min_seconds","lane_id"}
    if not (metric & rule.keys()) and any(k in rule for k in ("count","ahead_of","corridor")):
        if gap:
            raise ValueError("gap tolerance requires a single-track rule")
        for hit in scenarios.query_tracks(clip["tracks"],clip["context"],clip["tags"],rule):
            emit(code,hit["frames"],hit["tracks"],hit["needs"])
        return result
    if set(rule)&{"count","ahead_of","corridor"}:
        raise ValueError("multi-track metric query unsupported")
    classes=rule.get("classes")
    duration=rule.get("frames",3)
    if (not isinstance(classes,list) or not classes or not all(isinstance(k,str) and k for k in classes)
            or type(duration)!=int or duration<1):
        raise ValueError("invalid classes or duration")
    for k in (metric|{"min_m","max_m"}) & rule.keys()-{"lane_id"}:
        if type(rule[k]) not in (float,int) or not math.isfinite(rule[k]) or rule[k]<0:
            raise ValueError("invalid physical bound")
    if rule.get("min_m",0)>rule.get("max_m",250):
        raise ValueError("invalid range")
    def match(d):
        if d.get("raw_label",d["label"]) not in classes or rule.get("rider") and not d.get("rider_support"):
            return False
        if ("min_m" in rule or "max_m" in rule) and not rule.get("min_m",0)<=d.get("range_m",-1)<=rule.get("max_m",250):
            return False
        if "lane_id" in rule and ("lane_id" not in d or d["lane_id"]!=rule["lane_id"]):
            return False
        if "ego_half_width_m" in rule and not (d.get("x_m",-1)>0 and abs(d["y_m"])<=rule["ego_half_width_m"]):
            return False
        if "ttc_s" in rule and not d.get("longitudinal_ttc_s",math.inf)<rule["ttc_s"]:
            return False
        if "lateral_speed_mps" in rule and ("relative_vy" not in d or abs(d["relative_vy"])<rule["lateral_speed_mps"]):
            return False
        return True
    for tid,track in enumerate(clip["tracks"]):
        if gap and set(rule)&{"ttc_s","lateral_speed_mps"}:
            track=[dict(d) for d in track]
            positions={(d["frame"],d.get("raw_label",d["label"]),tuple(d["box"])):(d["x_m"],d["y_m"])
                       for d in track if "x_m" in d and "y_m" in d}
            _motion(track,clip.get("times"),{},positions,gap)
        # A measured contradiction is not missing data.
        matched=[]
        blocked=set()
        for d in track:
            if match(d):
                matched.append(d)
            elif (d.get("raw_label",d["label"]) not in classes
                  or ("range_m" in d and not rule.get("min_m",0)<=d["range_m"]<=rule.get("max_m",250))
                  or ("ego_half_width_m" in rule and "x_m" in d and
                      (d["x_m"]<=0 or abs(d["y_m"])>rule["ego_half_width_m"]))
                  or ("ttc_s" in rule and "relative_vx" in d)
                  or ("lateral_speed_mps" in rule and "relative_vy" in d)
                  or ("lane_id" in rule and "lane_id" in d) or rule.get("rider")):
                blocked.add(d["frame"])
        for run in _runs(matched,gap,blocked):
            ids=[d["frame"] for d in run]
            if len(ids)<duration:
                continue
            if "min_seconds" in rule:
                ts=clip.get("times")
                if not ts or ts[ids[-1]]-ts[ids[0]]<rule["min_seconds"] or any(ts[i]-ts[i-1]>1 for i in ids[1:]):
                    continue
            emit(code,ids,[tid],"人工确认目标及事件范围")
    return result


def select_events(events, limit, vectors=None, similarity=.97, quotas=None):
    """Keep the strongest complete event first, without merging different queries."""
    if limit<1 or not 0<similarity<=1:
        raise ValueError("invalid selection policy")
    selected,seen,embeddings,counts=[],defaultdict(set),defaultdict(list),Counter()
    for e in sorted(events,key=lambda x:(-int(x["complete"]),-x["visibility"],x["uid"],x["start"])):
        level=e["difficulty"]
        if quotas and counts[level]>=quotas.get(level,0):
            continue
        key=e.get("query",e["code"])
        hashes=set(filter(None,e["frame_hashes"]))
        if hashes and len(seen[key]&hashes)/len(hashes)>=.5:
            continue
        vec=(vectors or {}).get(e["key_sha"])
        if vec is not None:
            u=_unit(vec)
            if any(u@v>=similarity for v in embeddings[key]):
                continue
            embeddings[key].append(u)
        seen[key].update(hashes)
        selected.append(e)
        counts[level]+=1
        if len(selected)>=limit:
            break
    return selected

def _pack(value):
    return zlib.compress(json.dumps(value,ensure_ascii=False,allow_nan=False).encode(),1)


def _unpack(value):
    return json.loads(zlib.decompress(value))


def _revision(row):
    return hashlib.sha256(row["evidence"]+row["confirmed"].encode()+(row["context"] or b"")).hexdigest()


def _record(row, *, stored_signs=False):
    if __package__:
        from . import clip_evidence as ce
    else:
        import clip_evidence as ce
    detection=_unpack(row["evidence"])["detection"]
    frames=detection["frames"]
    item=_unpack(row["payload"])
    if not frames or any(f["index"]!=i for i,f in enumerate(frames)):
        raise ValueError("unaligned clip")
    if item.get("frame_paths")!=[f["path"] for f in frames]:
        raise ValueError("frame source mismatch")
    times=item.get("frame_timestamps")
    if times and (len(times)!=len(frames) or not all(math.isfinite(t) for t in times)
                  or any(a>=b for a,b in zip(times,times[1:]))):
        raise ValueError("invalid timestamps")
    tags=json.loads(row["confirmed"])
    data=_unpack(row["context"]) if row["context"] else {}
    lidar=data.get("lidar_events") or {}
    if os.getenv("SCENE_DISABLE_LIDAR")=="1":
        ctx={"lidar_events":{}}
        sensor_source=None
    else:
        ctx={"lidar_events":{k:lidar[k] for k in ("state","camera_object_ranges","ego_geometry",
                                                  "ego_speed_mps","events","timestamps") if k in lidar}}
        sensor_source=({k:item[k] for k in ("sensor_root","native_sensor","frame_paths","frame_timestamps") if k in item}
                       if item.get("sensor_root") else None)
    ctx["road_observations"] = (data.get("geometry") or {}).get("observations") or []
    tracks=ce.tracks(frames,ce.object_detections)
    for f in frames:
        f["bumps"]=[dict(h,label="speed_bump",raw_label="speed_bump",score=h.get("similarity",0))
                    for h in (f.get("speed_bumps") or {}).get("candidates",[]) if h.get("box_norm")]
        for h in f["bumps"]:
            h["box"]=h["box_norm"]
    if any(f["bumps"] for f in frames):
        tracks.extend(ce.tracks(frames,lambda f:f["bumps"]))
    if stored_signs:
        def recorded(frame):
            hits=[]
            for d in frame.get("signs",[]):
                tier=ce.sign_decision(d)
                if tier not in ("front","review") or d.get("label") not in ce.RAW_SIGN_LABEL or not ce.valid_detection(d):
                    continue
                if tier!="review" and d["score"]<.45:
                    continue
                item=dict(d,label="traffic sign",raw_label="traffic sign",tsr_class=d["label"],
                          source="stored_sign",expanded=True)
                if tier=="review":
                    item.update(decision="review",needs_review=True,priority=False)
                hits.append(item)
            return hits
        tracks.extend(ce.tracks(frames,recorded))
    depth,pos=_positions(ctx)
    fields={"frame","box","label","raw_label","score","lane_id","rider_support","scale"}
    if stored_signs:
        fields.update(("source","tsr_class","expanded","sign_policy","tsr_release","country","fine_code",
                       "fine_score","decision","needs_review","priority","detail"))
    tracks=[[{k:v for k,v in d.items() if k in fields} for d in t] for t in tracks]
    for track in tracks:
        _motion(track,times,depth,pos)
    clock=(tags.get("time") or [None])[0]
    presets=scenarios.candidates(tracks,clock)+scenarios.contextual(tracks,ctx,clock,tags)
    keep=("index","path","source_version","source_sha256","readable","height","width","luma")
    weak=[dict(frame=f["index"],label=d["label"],score=d["score"],box=d["box"])
          for f in frames if f.get("readable") for d in f.get("objects",[])
          if d.get("label") in ("car","truck","bus") and .15<=d.get("score",0)<.45
          and ce.valid_detection(d)]
    return dict(uid=row["id"],group=row["video"],source_hash=row["src_hash"],project=row["project"],
                vehicle_proposals=weak,sensor_source=sensor_source,
                revision=_revision(row),policy=row["policy"],frames=[{k:f[k] for k in keep if k in f} for f in frames],
                times=times,tags=tags,tracks=tracks,context=ctx,presets=presets)


class SceneIndex:
    def __init__(self,path):
        self.db=sqlite3.connect(str(path))
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS clips(uid TEXT PRIMARY KEY,project TEXT,signature TEXT,payload BLOB);
        CREATE TABLE IF NOT EXISTS facets(term TEXT,uid TEXT,PRIMARY KEY(term,uid)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS by_uid ON facets(uid);
        CREATE TABLE IF NOT EXISTS vectors(model TEXT,sha TEXT,vec BLOB,PRIMARY KEY(model,sha)) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS sources(sha TEXT, uid TEXT, frame INTEGER, PRIMARY KEY(sha,uid,frame));
        CREATE INDEX IF NOT EXISTS source_uid ON sources(uid);
        CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT);
        """)
        self.version=VERSION+":"+scenarios.VERSION+":"+hashlib.sha256(
            b"".join((Path(__file__).parent/name).read_bytes() for name in
                     ("scene_mining.py","clip_evidence.py","perception_scenarios.py","scene_truck.py"))).hexdigest()

    def close(self):
        self.db.close()

    def sync(self,source,project,limit=None):
        if not project or (limit is not None and limit<1):
            raise ValueError("invalid source or sample size")
        sql="""SELECT c.id,c.src_hash,c.video,c.project,e.policy,e.evidence,e.context,e.confirmed,d.payload
               FROM clips c JOIN evidence_records e ON c.id=e.id AND c.src_hash=e.source_hash
               JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.project=? ORDER BY c.id LIMIT ?"""
        ids=set()
        stats=Counter()
        with closing(sqlite3.connect(Path(source).resolve().as_uri()+"?mode=ro",uri=True)) as src,self.db:
            src.row_factory=sqlite3.Row
            old=self.db.execute("SELECT v FROM meta WHERE k='version'").fetchone()
            if old and old[0]!=self.version:
                raise ValueError("index version mismatch; rebuild in another file")
            self.db.execute("INSERT OR REPLACE INTO meta VALUES('version',?)",(self.version,))
            for row in src.execute(sql,(project,limit or -1)):
                uid=row["id"]
                ids.add(uid)
                signature=hashlib.sha256(json.dumps([row[k] for k in ("project","video","src_hash","policy")]).encode()
                                         +row["payload"]+_revision(row).encode()).hexdigest()
                if self.db.execute("SELECT 1 FROM clips WHERE uid=? AND signature=?",(uid,signature)).fetchone():
                    stats["reused"]+=1
                    continue
                record=_record(row)
                terms={"class:"+d.get("raw_label",d["label"]) for t in record["tracks"] for d in t}
                terms.update("event:"+h["code"] for h in record["presets"])
                if record["vehicle_proposals"] or terms.intersection({"class:car","class:bus","class:truck"}):
                    terms.add("event:back_truck")
                terms.update(k+":"+val for k,v in record["tags"].items() if isinstance(v,list)
                             for val in v if isinstance(val,str))
                self.db.execute("DELETE FROM facets WHERE uid=?",(uid,))
                self.db.execute("DELETE FROM sources WHERE uid=?",(uid,))
                self.db.executemany("INSERT INTO sources VALUES(?,?,?)",
                    ((f["source_sha256"],uid,f["index"]) for f in record["frames"]
                     if f.get("readable") and f.get("source_sha256")))
                self.db.execute("INSERT OR REPLACE INTO clips VALUES(?,?,?,?)",(uid,project,signature,_pack(record)))
                self.db.executemany("INSERT INTO facets VALUES(?,?)",((term,uid) for term in terms))
                stats.update(indexed=1,frames=len(record["frames"]),tracks=len(record["tracks"]))
            if limit is None:
                stale={r[0] for r in self.db.execute("SELECT uid FROM clips WHERE project=?",(project,))}-ids
                for table in ("facets","clips","sources"):
                    self.db.executemany("DELETE FROM "+table+" WHERE uid=?",((uid,) for uid in stale))
                stats["removed"]=len(stale)
        return dict(stats)

    def get(self,uid):
        if self.db.execute("SELECT v FROM meta WHERE k='version'").fetchone()!=(self.version,):
            raise ValueError("stale index")
        row=self.db.execute("SELECT payload FROM clips WHERE uid=?",(uid,)).fetchone()
        if not row:
            raise KeyError(uid)
        return _unpack(row[0])

    def search(self,rule,project=None):
        terms = ["event:"+rule["code"]] if rule.get("code") in scenarios.TITLES else [
            "class:"+c for c in rule.get("classes",[])]
        if rule.get("code")=="speed_bump":
            terms=["class:speed_bump"]
        if not terms:
            raise ValueError("scene code or classes required")
        sql="SELECT DISTINCT uid FROM facets WHERE term IN ("+",".join("?" for _ in terms)+")"
        if project:
            sql+=" AND uid IN (SELECT uid FROM clips WHERE project=?)"
            terms.append(project)
        for field in ("time","weather","scene"):
            if field in rule:
                sql+=" AND uid IN (SELECT uid FROM facets WHERE term=?)"
                terms.append(field+":"+rule[field])
        for uid, in self.db.execute(sql+" ORDER BY uid",terms):
            for event in mine_events(self.get(uid),rule):
                yield dict(event,query=json.dumps(rule,sort_keys=True,ensure_ascii=False))

    def add_vectors(self,model,items):
        if not model:
            raise ValueError("missing embedding version")
        with self.db:
            for key,vector in items:
                if not key:
                    raise ValueError("missing frame digest")
                self.db.execute("INSERT OR REPLACE INTO vectors VALUES(?,?,?)",(model,key,_unit(vector).tobytes()))

    def similar(self,model,queries,limit=50):
        import heapq
        bank=np.stack([_unit(q) for q in queries])
        if limit<1:
            raise ValueError("invalid search limit")
        def scores():
            cursor=self.db.execute("SELECT sha,vec FROM vectors WHERE model=? AND sha IN (SELECT sha FROM sources)",(model,))
            while True:
                part=cursor.fetchmany(1024)
                if not part:
                    break
                x=np.stack([np.frombuffer(blob,np.float32) for _,blob in part])
                for (key,_),score in zip(part,(x@bank.T).max(1)):
                    yield float(score),key
        return heapq.nlargest(limit,scores())

    def coverage(self,model=None,rule=None,project=None):
        rule=rule or {}
        need_time=bool(set(rule)&{"min_seconds","ttc_s","lateral_speed_mps"})
        need_xy=bool(set(rule)&{"ego_half_width_m","ttc_s","lateral_speed_mps"})
        need_range=bool(set(rule)&{"min_m","max_m","ahead_of"}) or rule.get("code") in {
            "following_truck","motorcycle_depth","near_obstacle"}
        counts=dict(clips=0,frames=0,indexed_frames=0,missing_time=0,missing_metric=0,skipped=0)
        for uid, in self.db.execute("SELECT uid FROM clips WHERE ? IS NULL OR project=?",(project,project)):
            rec=self.get(uid)
            counts["clips"]+=1
            counts["frames"]+=len(rec["frames"])
            if model:
                counts["indexed_frames"]+=self.db.execute(
                    "SELECT COUNT(*) FROM sources JOIN vectors USING(sha) WHERE uid=? AND model=?",
                    (uid,model)).fetchone()[0]
            detections=[d for t in rec["tracks"] for d in t]
            no_time=need_time and not rec["times"]
            no_metric=(need_xy and not any("x_m" in d for d in detections)) or (
                need_range and not any("range_m" in d for d in detections))
            counts["missing_time"]+=int(no_time)
            counts["missing_metric"]+=int(no_metric)
            counts["skipped"]+=int(no_time or no_metric)
        counts["skipped_fraction"]=counts["skipped"]/counts["clips"] if counts["clips"] else None
        if model:
            counts["vector_fraction"]=counts["indexed_frames"]/counts["frames"] if counts["frames"] else None
        return counts

    def embed(self, model, encode, stride=1, limit=None,interval=None):
        """Materialize missing vectors only. encode receives digest-bound frame records."""
        if type(stride)!=int or stride<1 or (limit is not None and limit<1):
            raise ValueError("invalid embedding budget")
        if interval is not None and (not math.isfinite(interval) or interval<=0):
            raise ValueError("invalid time interval")
        def missing():
            seen=set()
            for uid, in self.db.execute("SELECT uid FROM clips ORDER BY uid"):
                rec=self.get(uid)
                for i in sampling_indices(rec,stride,interval):
                    f=rec["frames"][i]
                    key=f.get("source_sha256")
                    if not key or key in seen or not f.get("readable"):
                        continue
                    seen.add(key)
                    if not self.db.execute("SELECT 1 FROM vectors WHERE model=? AND sha=?",(model,key)).fetchone():
                        yield key,uid,i
        import itertools
        cursor=itertools.islice(missing(),limit)
        count=0
        while True:
            batch=list(itertools.islice(cursor,6))
            if not batch:
                break
            frames=[self.get(uid)["frames"][i] for _,uid,i in batch]
            if any(f["source_sha256"]!=row[0] for f,row in zip(frames,batch)):
                raise ValueError("unaligned source")
            vectors=encode(frames)
            if len(vectors)!=len(frames):
                raise ValueError("incomplete embeddings")
            self.add_vectors(model,[(key,v) for (key,_,_),v in zip(batch,vectors)])
            count+=len(batch)
        return count

    def visual_search(self,model,queries,description,limit=50):
        for score,key in self.similar(model,queries,limit):
            for uid,i in self.db.execute("SELECT uid,frame FROM sources WHERE sha=? ORDER BY uid,frame",(key,)):
                clip=self.get(uid)
                event=_event(clip,"visual",[i],[],"外观或语义相似，需人工确认",3,3)
                if not clip.get("times"):
                    a,b=max(0,i-2),min(len(clip["frames"])-1,i+2)
                    event.update(start=a,end=b,frame_hashes=[f.get("source_sha256") for f in clip["frames"][a:b+1]])
                yield dict(event,similarity=score,query=description,embedding_model=model)

def sampling_indices(clip,stride=5,interval=.5):
    times=clip.get("times")
    n=len(clip["frames"])
    if not times or interval is None:
        return range(0,n,stride)
    chosen=[]
    next_time=times[0]
    for i,t in enumerate(times):
        if t>=next_time-1e-6:
            chosen.append(i)
            next_time=times[0]+(math.floor((t-times[0]+1e-6)/interval)+1)*interval
    return chosen




