"""Content-addressed media, stable timelines and disposable model evidence.

Catalog entries never represent human decisions. A failed lookup is a miss, never
a negative detection. All blobs are path-free and carry a checksum.
"""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
import zlib

VERSION="scene-assets-1"


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def stamp(s):
    # Windows stat reports creation time while fstat may return modification time.
    return ":".join(map(str,(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,
                             s.st_ctime_ns if os.name!="nt" else 0)))


class Catalog:
    def __init__(self,root):
        self.path=Path(root)/"scene-assets.sqlite3"
        with closing(self.connect()) as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS assets(sha TEXT PRIMARY KEY,bytes INTEGER,created REAL);
            CREATE TABLE IF NOT EXISTS locations(path TEXT PRIMARY KEY,sha TEXT,stamp TEXT,checked REAL);
            CREATE INDEX IF NOT EXISTS locations_by_sha ON locations(sha);
            CREATE TABLE IF NOT EXISTS segments(clip TEXT PRIMARY KEY, media TEXT, timeline BLOB);
            CREATE INDEX IF NOT EXISTS by_media ON segments(media);
            CREATE TABLE IF NOT EXISTS frame_index(sha TEXT, clip TEXT, pos INTEGER, PRIMARY KEY(sha,clip,pos));
            CREATE INDEX IF NOT EXISTS frames_by_clip ON frame_index(clip);
            CREATE TABLE IF NOT EXISTS predictions(clip TEXT,capability TEXT,version TEXT,label TEXT,
                  PRIMARY KEY(clip,capability,version,label));
            CREATE INDEX IF NOT EXISTS predicted_labels ON predictions(label,capability,version);
            CREATE TABLE IF NOT EXISTS cache(asset TEXT, capability TEXT, version TEXT,
                checksum TEXT, payload BLOB, created REAL, PRIMARY KEY(asset,capability,version));
            """)

    def connect(self):
        return sqlite3.connect(str(self.path),timeout=20)

    def identify(self,path,pulse=None):
        path=Path(path)
        first=path.stat()
        rev=stamp(first)
        if path.is_symlink() or not path.is_file() or path.resolve()!=path:
            raise ValueError("不可索引的文件路径")
        with closing(self.connect()) as db:
            existing=db.execute("SELECT sha FROM locations WHERE path=? AND stamp=?",(str(path),rev)).fetchone()
        if existing and os.name!="nt":
            return existing[0],rev
        h=hashlib.sha256()
        with path.open("rb") as f:
            if stamp(os.fstat(f.fileno()))!=rev:
                raise ValueError("校验前文件已变化")
            for block in iter(lambda:f.read(4<<20),b""):
                h.update(block)
                if pulse:
                    pulse()
            if stamp(os.fstat(f.fileno()))!=rev or stamp(path.stat())!=rev:
                raise ValueError("校验中源文件变化")
        sha=h.hexdigest()
        with closing(self.connect()) as db,db:
            db.execute("INSERT OR IGNORE INTO assets VALUES(?,?,?)",(sha,first.st_size,time.time()))
            db.execute("INSERT OR REPLACE INTO locations VALUES(?,?,?,?)",(str(path),sha,rev,time.time()))
        return sha,rev

    def get(self,asset,capability,version):
        with closing(self.connect()) as db:
            row=db.execute("SELECT checksum,payload FROM cache WHERE asset=? AND capability=? AND version=?",
                           (asset,capability,version)).fetchone()
        if not row or hashlib.sha256(row[1]).hexdigest()!=row[0]:
            return None
        return json.loads(zlib.decompress(row[1]))

    def put(self,asset,capability,version,value):
        blob=zlib.compress(json.dumps(value,ensure_ascii=False,allow_nan=False).encode(),2)
        with closing(self.connect()) as db,db:
            db.execute("INSERT OR REPLACE INTO cache VALUES(?,?,?,?,?,?)",
                       (asset,capability,version,hashlib.sha256(blob).hexdigest(),blob,time.time()))
            if capability=="objects":
                db.execute("DELETE FROM frame_index WHERE clip=?",(asset,))
                db.executemany("INSERT INTO frame_index VALUES(?,?,?)",
                         ((f["source_sha256"],asset,i) for i,f in enumerate(value["frames"])))
                labels=value["classes"]
            elif capability.startswith("environment:"):
                labels=[value["label"]] if value["margin"]>0 else []
            elif capability=="ground":
                labels={d["label"] for track in value for d in track}
            elif capability=="bump":
                labels=["speed_bump"] if any(f["candidates"] for f in value) else []
            else:
                return
            db.execute("DELETE FROM predictions WHERE clip=? AND capability=? AND version=?",(asset,capability,version))
            db.executemany("INSERT INTO predictions VALUES(?,?,?,?)",((asset,capability,version,k) for k in labels))

    def segment(self,item):
        timeline={k:item[k] for k in ("frame_timestamps","source_frame_indices")}
        with closing(self.connect()) as db,db:
            db.execute("INSERT OR IGNORE INTO segments VALUES(?,?,?)",
                       (item["asset_clip"],item["asset_id"],zlib.compress(json.dumps(timeline).encode())))

    def verify(self,item):
        refs=item.get("asset_refs") or []
        if not refs:
            raise ValueError("缺少资产来源")
        with closing(self.connect()) as db:
            for name,sha in refs:
                path=Path(name)
                actual=db.execute("SELECT sha,stamp FROM locations WHERE path=?",(name,)).fetchone()
                if not actual or actual!=(sha,stamp(path.stat())) or path.resolve()!=path:
                    raise ValueError("源文件已改变或移动，请重新提交当前路径校验")

    def video(self,path,sha,dense=False,sampling=None):
        from raw_intake import decode_video
        import source_frames
        # VIN and ordinary videos use distinct timestamp policies.
        reader=source_frames.reader()
        policy="vin" if reader.is_vin(str(path)) else "video"
        version=digest([VERSION,policy,"native-frames",120]) if dense else digest([VERSION,policy,"0.5s",20])
        if sampling is not None:
            version=digest([VERSION,policy,"sampled-1",sampling])
        timeline=self.get(sha,"timeline",version)
        if timeline is None:
            if sampling is not None or dense:
                timeline=native_windows(path,reader,policy,sampling)
            else:
                timeline=[{k:v for k,v in r.items() if k not in ("video_id","clip_id","frame_paths","source_revision")}
                          for r in decode_video(path)]
            self.put(sha,"timeline",version,timeline)
        tag=reader.version(str(path))
        for i,r in enumerate(timeline):
            frames=[reader.video_ref(str(path),tag,n,f"{sha[:16]}_{n:010d}.jpg") for n in r["source_frame_indices"]]
            yield dict(r,clip_id=f"{path.stem}-{i:06d}",video_id=str(path),source_revision=sha,
                       **({"source_sampling":sampling} if sampling else {}),
                       frame_paths=frames,asset_refs=[[str(path),sha]],asset_id=sha,
                       asset_clip=digest([sha,version,r["source_frame_indices"],r["frame_timestamps"]]))


def sampling_spec(value):
    if value is None:
        return {"unit":"seconds","value":1.0}
    if not isinstance(value,dict) or set(value)!={"unit","value"}:
        raise ValueError("抽帧策略格式无效")
    unit,n=value["unit"],value["value"]
    if unit=="frames" and type(n)==int and 1<=n<=1000:
        return dict(unit=unit,value=n)
    if unit=="seconds" and type(n) in (int,float) and .01<=n<=60:
        return dict(unit=unit,value=float(n))
    raise ValueError("每 0.01 至 60 秒或每 1 至 1000 帧抽一帧")


def selected_frames(times,sampling):
    """First native frame at or after each tick. No duplicate or synthetic frames."""
    import math
    spec=sampling_spec(sampling)
    if not times or not all(map(math.isfinite,times)) or any(b<=a for a,b in zip(times,times[1:])):
        raise ValueError("时间轴为空、非递增或无效")
    if spec["unit"]=="frames":
        return list(range(0,len(times),spec["value"]))
    interval=spec["value"]
    selected=[]
    tick=0
    for i,t in enumerate(times):
        elapsed=t-times[0]
        if elapsed+1e-6>=tick*interval:
            selected.append(i)
            tick=math.floor((elapsed+1e-6)/interval)+1
    return selected


def native_windows(path,reader,policy,sampling=None):
    """Sample once on the original timeline, before cutting non-overlapping clips."""
    import math
    import cv2
    source=str(path)
    capture=reader.capture(source)
    try:
        fps=float(capture.get(cv2.CAP_PROP_FPS))
        count=int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if not capture.isOpened() or not math.isfinite(fps) or not 0<fps<1000 or count<=0:
            raise ValueError("无法获取视频帧率或帧数")
    finally:
        capture.release()
    if policy=="vin":
        from vin_reader import index
        frames=index(source,reader.version(source))
        if not frames:raise ValueError("VIN 无有效帧")
        times=[(f.ns-frames[0].ns)/1e9 for f in frames]
        if any(a>=b for a,b in zip(times,times[1:])):
            raise ValueError("VIN 时间戳不连续")
        count=len(times)
    else:
        times=[i/fps for i in range(count)]
    indices=selected_frames(times,sampling) if sampling else list(range(count))
    size=min(120,max(3,round(fps*5))) if not sampling or sampling==dict(unit="frames",value=1) else 20
    count=len(indices)
    windows=math.ceil(count/size)
    result=[]
    for i in range(windows):
        a,b=i*count//windows,(i+1)*count//windows
        ids=indices[a:b]
        result.append(dict(fps=fps,start_timestamp=times[ids[0]],end_timestamp=times[ids[-1]],
            frame_timestamps=[times[k] for k in ids],source_frame_indices=ids,
            timestamp_basis="vin_timestamp_relative" if policy=="vin" else "frame_index/fps"))
    return result


def evidence_key(capability,model,extra=None):
    versions=getattr(model,"capabilities",{}) or {}
    identity=versions.get(capability) or model.identity.split("+review@")[0]
    if capability=="bump":
        identity=versions.get(capability) or model.identity
    return digest([VERSION,capability,identity,extra])


def asset_evidence(root,frame_sha,capability,version):
    """Read-only cross-business lookup. A result is machine evidence only."""
    path=Path(root)/"scene-assets.sqlite3"
    if not path.is_file():
        return []
    result=[]
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        for clip,i,media,expected,raw in db.execute("""SELECT f.clip,f.pos,s.media,c.checksum,c.payload
            FROM frame_index f JOIN segments s USING(clip) JOIN cache c ON c.asset=f.clip
            WHERE f.sha=? AND c.capability=? AND c.version=?""",(frame_sha,capability,version)):
            if hashlib.sha256(raw).hexdigest()!=expected:
                continue
            value=json.loads(zlib.decompress(raw))
            if capability=="objects":
                value=[dict(d,track=j) for j,t in enumerate(value["tracks"]) for d in t if d["frame"]==i]
            result.append(dict(clip=clip,media=media,frame=i,capability=capability,version=version,
                               origin="prediction",training_eligible=False,review_only=True,evidence=value))
    return result
