"""Content-addressed primitive outputs, below the scheduler's admission boundary.

Only pure visual operators. No job, track, specialist, threshold decision, label,
reference selection or vote is restored from this store.
"""
from collections import Counter,OrderedDict
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import numpy as np

VERSION="frame-results-1.1"
OPS={"image","describe","ground","detect"}


def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_digest(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(4<<20),b""):
            h.update(block)
    return h.hexdigest()


def contract(core,device):
    import torch
    from importlib import metadata
    def package(name):
        try:return metadata.version(name)
        except metadata.PackageNotFoundError:return None
    manifest=core.manifest()
    gpu=torch.cuda.get_device_properties(device)
    abi=fingerprint([VERSION,core.release_id(),manifest["protocol"],manifest["schema"],
                     torch.__version__,torch.version.cuda,torch.backends.cudnn.version(),
                     torch.backends.cuda.matmul.allow_tf32,torch.backends.cudnn.allow_tf32,
                     gpu.name,gpu.major,gpu.minor,package("ultralytics"),package("transformers"),
                     os.getenv("PERCEPTION_TRT_DIR")])
    models={}
    for name in set(core.DETECTORS)|set(core.ENCODERS)|{core.GROUND,core.DINO}:
        files=manifest["artifacts"].get(name)
        if not files or not all(f[1] for f in files):
            continue
        parts=[]
        for path,size,mtime in files:
            if core.model_identity(path)!=[path,size,mtime]:
                raise ValueError("model changed while binding frame cache")
            parts.append((path,file_digest(path)))
            if core.model_identity(path)!=[path,size,mtime]:
                raise ValueError("model changed while hashing weights")
        models[name]=fingerprint([abi,name,parts])
    return dict(models=models,ground=core.GROUND,describe=core.DINO,half=True,
                trt=bool(os.getenv("PERCEPTION_TRT_DIR")),trt_weight=core.OBJECT_MODEL)


def inputs(op,p,arrays,scope):
    if op not in OPS or not arrays:
        return None
    if op=="image":
        if p.get("keys")!=["pixel_values"] or len(arrays)!=1 or arrays[0].ndim!=4 or not 1<=len(arrays[0])<=32:
            return None
        frames=arrays[0]
        name=p.get("name")
    elif op=="detect":
        # The legacy TensorRT switch affects only the vehicle model. Open-vocabulary
        # requests carry a separate validated engine/weight digest in their parameters.
        if (scope.get("trt") and scope.get("trt_weight",p.get("weight"))==p.get("weight")) or len({a.shape for a in arrays})!=1:
            return None
        name=p.get("weight")
        frames=arrays
    else:
        if op=="ground" and len(arrays)!=1:
            return None
        name=scope[op]
        frames=arrays
    if not isinstance(name,str) or name not in scope["models"]:
        return None
    if any(a.ndim!=3 or not a.size or (op!="image" and (a.dtype!=np.uint8 or a.shape[-1]!=3))
           for a in frames):
        return None
    params=dict(p)
    if op=="ground":
        if not isinstance(p.get("labels"),dict):
            return None
        params["labels"]=list(p["labels"].items())  # Token spans depend on order.
    # CUDA kernels and reduction order can depend on batch size. In particular
    # the approved half-precision SigLIP is not bitwise stable across sizes.
    common=canonical([VERSION,op,scope["models"][name],name,params,len(frames)])
    keys=[]
    for a in frames:
        if op=="image" and scope.get("half") and a.dtype==np.float32:
            # The frozen CUDA service converts float pixels to half before inference.
            a=a.astype(np.float16)
        h=hashlib.sha256(common)
        h.update(canonical([a.dtype.str,a.shape]))
        h.update(memoryview(np.ascontiguousarray(a)).cast("B"))
        keys.append(h.digest())
    return keys


def valid(op,meta,a,frame):
    if not isinstance(meta,dict):
        return False
    if op=="ground":
        h,w=frame.shape[:2]
        if not isinstance(meta.get("hits"),list):
            return False
        for d in meta["hits"]:
            l,t,r,b=d["box"]
            if not (0<=l<r<=w and 0<=t<b<=h and 0<=d["score"]<=1 and isinstance(d["label"],str)):
                return False
        return a is None
    if a is None or a.dtype!=np.float32 or not np.isfinite(a).all():
        return False
    if op=="detect":
        names=meta.get("names")
        h,w=frame.shape[:2]
        return bool(isinstance(names,list) and names and a.ndim==2 and a.shape[1]==6
            and np.all(a[:,:2]>=0) and np.all(a[:,2:4]<=[w,h]) and np.all(a[:,2:4]>a[:,:2])
            and np.all((a[:,4]>=0)&(a[:,4]<=1)) and np.all((a[:,5]>=0)&(a[:,5]<len(names))&(a[:,5]%1==0)))
    return a.ndim==(1 if op=="image" else 2) and a.size>0


def encode(meta,array):
    head=canonical([meta,None if array is None else array.shape])
    return struct.pack("!I",len(head))+head+(b"" if array is None else array.tobytes())


def decode(blob):
    n=struct.unpack("!I",blob[:4])[0]
    meta,shape=json.loads(blob[4:4+n])
    tail=blob[4+n:]
    if shape is None and tail:
        raise ValueError("unexpected tensor")
    return meta,None if shape is None else np.frombuffer(tail,dtype=np.float32).reshape(shape).copy()


class FrameCache:
    """One SQLite writer in the existing GPU scheduler; bounded FIFO, no pickle."""
    def __init__(self,path,scope,limit=8<<30):
        self.scope=scope
        self.limit=limit
        self.stats=Counter()
        self.db=sqlite3.connect(str(path),timeout=.15,check_same_thread=False)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS results(
              key BLOB PRIMARY KEY, checksum BLOB NOT NULL, data BLOB NOT NULL);
        """)
        self.size=self.db.execute("SELECT coalesce(sum(length(data)+160),0) FROM results").fetchone()[0]

    def close(self):
        self.db.close()

    def status(self):
        return dict(version=VERSION,bytes=self.size,max_bytes=self.limit,metrics=self.stats.copy())

    def read(self,key,op,frame):
        row=self.db.execute("SELECT checksum,data FROM results WHERE key=?",(key,)).fetchone()
        if row:
            try:
                if hashlib.sha256(key+row[1]).digest()==row[0]:
                    meta,a=decode(row[1])
                    if valid(op,meta,a,frame):
                        return meta,a
            except (ValueError,TypeError,KeyError,IndexError,OverflowError,struct.error):
                pass
            self.stats["corrupt"]+=1
        return None

    def save(self,records):
        size=self.size
        with self.db:
            for key,meta,a in records:
                blob=encode(meta,a)
                if len(blob)+160>min(self.limit,2<<20):
                    continue
                prior=self.db.execute("SELECT length(data) FROM results WHERE key=?",(key,)).fetchone()
                size+=len(blob)+160-(prior[0]+160 if prior else 0)
                self.db.execute("INSERT OR REPLACE INTO results VALUES(?,?,?)",
                                (key,hashlib.sha256(key+blob).digest(),blob))
            while size>self.limit:
                oldest=self.db.execute("SELECT rowid,length(data)+160 FROM results ORDER BY rowid LIMIT 256").fetchall()
                if not oldest:break
                for rid,cost in oldest:
                    self.db.execute("DELETE FROM results WHERE rowid=?",(rid,))
                    size-=cost
                    self.stats["evicted"]+=1
                    if size<=self.limit*.95:break
        self.size=size

    def run(self,backend,op,p,arrays,refresh=False):
        try:
            keys=inputs(op,p,arrays,self.scope)
        except (TypeError,ValueError,OverflowError):
            keys=None
        if not keys:
            return backend.run(op,p,arrays)
        frames=arrays[0] if op=="image" else arrays
        rows={}
        missing=OrderedDict()
        try:
            for i,key in enumerate(keys):
                if not refresh and key in rows:continue
                hit=None if refresh else self.read(key,op,frames[i])
                if hit is not None:rows[key]=hit
                else:missing.setdefault(key,i)
        except sqlite3.Error:
            self.stats["read_errors"]+=1
            return backend.run(op,p,arrays)
        if refresh:
            ids=list(range(len(keys)))
        else:
            ids=list(missing.values())
        self.stats[op+"_hits"]+=len(keys)-len(ids)
        self.stats[op+"_misses"]+=len(ids)
        if ids:
            # Preserve the frozen execution shape and slot for each missing
            # sample. Cached pixels never reach the model. Repeating a miss
            # costs compute, so expose the padding separately from cache hits.
            if len(ids)==len(keys):
                subset=arrays
            else:
                slots=[i if i in ids else ids[0] for i in range(len(keys))]
                subset=[frames[slots]] if op=="image" else [frames[i] for i in slots]
                self.stats[op+"_padding"]+=len(slots)-len(ids)
            meta,out=backend.run(op,p,subset)
            if op=="ground":
                if out:raise ValueError("unexpected ground outputs")
                predicted=[None]
            elif op=="detect":
                predicted=out
            else:
                if len(out)!=1:raise ValueError("invalid encoder output count")
                predicted=out[0]
            if len(predicted)!=len(keys):
                raise ValueError("incomplete inference batch")
            records=[]
            for i in ids:
                a=predicted[i]
                if not valid(op,meta,a,frames[i]):
                    raise ValueError("invalid inference result")
                rows[keys[i]]=meta,a
                records.append((keys[i],meta,a))
            try:
                self.save(records)
            except (sqlite3.Error,ValueError,TypeError):
                self.stats["write_errors"]+=1
            if len(ids)==len(keys):
                return meta,out
        meta=rows[keys[0]][0]
        if any(m!=meta for m,_ in rows.values()):
            self.stats["metadata_conflicts"]+=1
            return backend.run(op,p,arrays)
        if op=="ground":
            return meta,[]
        values=[rows[k][1] for k in keys]
        if op=="detect":
            return meta,[v.copy() for v in values]
        if len({v.shape for v in values})!=1:
            self.stats["shape_conflicts"]+=1
            return backend.run(op,p,arrays)
        return meta,[np.stack(values)]
