"""Reusable query-independent SigLIP feature cache for isolated scene pages."""
import hashlib,json,sqlite3
from contextlib import closing
import numpy as np
from PIL import Image


def score(root,pin,candidates,prompt,model,read):
    def key(kind,value):
        return hashlib.sha256(json.dumps([pin,kind,value],sort_keys=True).encode()).hexdigest()
    t=key("text-v1",prompt)
    todo={t:prompt}
    pairs=[]
    for _,frames in candidates:
        keys=[]
        for f in frames:
            if not f.get("source_sha256"):
                raise ValueError("missing image identity")
            k=key("rgb384-v1",f["source_sha256"])
            keys.append(k)
            todo[k]=f
        pairs.append(keys)
    dbpath=root/"sea6-vectors.db"
    if dbpath.is_symlink():
        raise ValueError("unsafe vector path")
    if model is None and not dbpath.is_file():
        raise FileNotFoundError("index not built")
    uri=dbpath.as_uri()+("?mode=ro" if model is None else "?mode=rwc")
    features={}
    with closing(sqlite3.connect(uri,uri=True,timeout=3)) as db:
        if model is not None:
            db.execute("create table if not exists vectors(k text primary key,v blob)")
        for k in list(todo):
            row=db.execute("select v from vectors where k=?",(k,)).fetchone()
            if row:
                v=np.frombuffer(row[0],dtype=np.float32)
                if len(v) and np.isfinite(v).all():
                    features[k]=v
                    del todo[k]
        if todo and model is None:
            raise FileNotFoundError("missing vector")
        for text in (True,False):
            keys=[k for k in todo if (k==t)==text]
            for i in range(0,len(keys),8):
                batch=keys[i:i+8]
                inputs=[todo[k] for k in batch]
                if text:
                    values=model.texts(inputs)
                else:
                    images=[Image.fromarray(read(f)[:,:,::-1]).resize((384,384)) for f in inputs]
                    values=model.vectors(images)
                values=np.asarray(values,dtype=np.float32)
                if values.ndim!=2 or len(values)!=len(batch) or not np.isfinite(values).all():
                    raise ValueError("invalid features")
                with db:
                    for k,v in zip(batch,values):
                        db.execute("insert or replace into vectors values(?,?)",(k,v.tobytes()))
                        features[k]=v
    return [max(float(features[k]@features[t]) for k in pair) for pair in pairs]


def prewarm_project(cache_root, pin, prompts, frame_pairs, model, read):
    """Batch-encode canonical gloss prompts and clip frame pairs into sea6-vectors.db."""
    if not frame_pairs and not prompts:
        return dict(reused=0, encoded=0)
    def key(kind, value):
        return hashlib.sha256(json.dumps([pin, kind, value], sort_keys=True).encode()).hexdigest()
    todo = {}
    for p in prompts:
        todo[key("text-v1", p)] = ("text", p)
    for pair in frame_pairs:
        for f in pair:
            sha = f.get("source_sha256")
            if sha and f.get("readable", True):
                todo[key("rgb384-v1", sha)] = ("image", f)
    cache_root.mkdir(parents=True, exist_ok=True)
    dbpath = cache_root / "sea6-vectors.db"
    if dbpath.is_symlink():
        raise ValueError("unsafe vector path")
    reused = 0
    with closing(sqlite3.connect(dbpath.as_uri() + "?mode=rwc", uri=True, timeout=5)) as db:
        db.execute("create table if not exists vectors(k text primary key,v blob)")
        for k in list(todo):
            row = db.execute("select v from vectors where k=?", (k,)).fetchone()
            if row:
                v = np.frombuffer(row[0], dtype=np.float32)
                if len(v) and np.isfinite(v).all():
                    reused += 1
                    del todo[k]
        encoded = 0
        for kind in ("text", "image"):
            keys = [k for k, (t, _) in todo.items() if t == kind]
            for i in range(0, len(keys), 8):
                batch = keys[i:i + 8]
                items = [todo[k][1] for k in batch]
                if kind == "text":
                    values = model.texts(items)
                else:
                    images = [Image.fromarray(read(f)[:, :, ::-1]).resize((384, 384)) for f in items]
                    values = model.vectors(images)
                values = np.asarray(values, dtype=np.float32)
                if values.ndim != 2 or len(values) != len(batch) or not np.isfinite(values).all():
                    raise ValueError("invalid features")
                with db:
                    for k, v in zip(batch, values):
                        db.execute("insert or replace into vectors values(?,?)", (k, v.tobytes()))
                        encoded += 1
    return dict(reused=reused, encoded=encoded)
