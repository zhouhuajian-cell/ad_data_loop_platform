"""Local, versioned memoization of per-frame model output, before human review."""
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import sqlite3
import time
import zlib

SCHEMA="frame-inference-v1"
# Source identity is the resolved frame path (including video reference) plus
# the digest of the payload actually read. Never use group names or task IDs.
FIELDS="""mode labels target condition exclude confidence similarity expand encoder detector
policy perception_release fusion_models tsr_route tsr_hub reference_sha256 visual_box
paint_trial lane_fork_sha256 router_sha256 bump_router bump_fusion bump_head_sha256
scene_condition road_evidence fusion_preview secondary_review mask_preview context_preview
road_preview scene_query""".split()

def _json(o):
    return json.dumps(o,ensure_ascii=False,allow_nan=False,separators=(",",":"),sort_keys=True).encode()

def strategy(cfg,revision):
    return hashlib.sha256(_json([SCHEMA,revision,{k:cfg[k] for k in FIELDS if k in cfg}])).hexdigest()

def _digest(scope,meta,rank):
    sha=meta.get("sha256")
    if not isinstance(sha,str) or not re.fullmatch("[0-9a-f]{64}",sha) or not meta.get("path"):return None
    return hashlib.sha256(_json([scope,str(meta["path"]),sha,meta.get("width"),meta.get("height"),rank])).digest()

def _valid(row):
    if not isinstance(row,list):return False
    for h in row:
        if not isinstance(h,dict) or not h.get("label") or h.get("error"):return False
        if h.get("qc3_check",{}).get("unavailable"):return False
        if any(k in h for k in ("manual_label","decision","human_confirmed")):return False
        b=h.get("box")
        if b is not None and (not isinstance(b,list) or len(b)!=4 or
                not all(isinstance(v,(int,float)) and math.isfinite(v) for v in b) or b[2]<=b[0] or b[3]<=b[1]):return False
    return True

class FrameCache:
    def __init__(self,root,stats,revision):
        self.stats=stats
        self.revision=revision
        self.db=None
        self.root=Path(root)
        try:
            path=self.root/"frame-inference-v1.sqlite3"
            if self.root.resolve()!=self.root or any(Path(str(path)+s).is_symlink() for s in ("","-wal","-shm","-journal")):
                raise ValueError("cache path")
            self.db=sqlite3.connect(path,timeout=.3)
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=NORMAL")
            self.db.execute("PRAGMA max_page_count=4194304")
            self.db.execute("CREATE TABLE IF NOT EXISTS hits(k BLOB PRIMARY KEY, payload BLOB NOT NULL, checksum BLOB NOT NULL) WITHOUT ROWID")
            self.writable=shutil.disk_usage(self.root).free>10*1024**3
            self.last_check=time.monotonic()
        except (OSError,ValueError,sqlite3.Error):
            self.close()
            stats["cache_unavailable"]=True

    def close(self):
        if self.db is not None:
            try:self.db.close()
            except sqlite3.Error:pass
            self.db=None

    def _read(self,key):
        if key is None:return None
        try:
            item=self.db.execute("SELECT payload,checksum FROM hits WHERE k=?",(key,)).fetchone()
            if not item:return None
            raw,check=item
            if hashlib.sha256(key+raw).digest()!=check:raise ValueError()
            un=zlib.decompressobj()
            value=un.decompress(raw,2**20)
            if not un.eof:raise ValueError()
            row=json.loads(value)
            if not _valid(row):raise ValueError()
            return row
        except (sqlite3.Error,TypeError,ValueError,zlib.error,AttributeError):
            self.stats["cache_errors"]=self.stats.get("cache_errors",0)+1
            return None

    def run(self,cfg,meta,predict,ranked=None,whole_batch=False):
        """predict takes original positions. Preserve order, negative results and exceptions."""
        n=len(meta)
        indices=list(range(n))
        if not self.db or not n:return predict(indices)
        if not cfg.get("policy") or not cfg.get("perception_release"):return predict(indices)
        try:
            scope=strategy(cfg,self.revision)
            keys=[_digest(scope,m,ranked[i] if ranked is not None else None) for i,m in enumerate(meta)]
            if whole_batch:
                if None in keys:raise ValueError("batch without digest")
                batch=hashlib.sha256(b"".join(keys)).digest()
                keys=[hashlib.sha256(batch+key+bytes([i])).digest() for i,key in enumerate(keys)]
        except (TypeError,ValueError,IndexError):return predict(indices)
        rows=[self._read(k) for k in keys]
        missing=[i for i in indices if rows[i] is None]
        if missing and whole_batch:missing=indices
        self.stats["cache_hits"]=self.stats.get("cache_hits",0)+n-len(missing)
        self.stats["cache_misses"]=self.stats.get("cache_misses",0)+len(missing)
        if not missing:return rows
        fresh=predict(missing)
        if len(fresh)!=len(missing):raise ValueError("incomplete frame inference")
        writes=[]
        for i,row in zip(missing,fresh):
            rows[i]=row
            if keys[i] is None:continue
            try:
                data=_json(row)
                if len(data)>=2**20 or not _valid(json.loads(data)):continue
                payload=zlib.compress(data,1)
                writes.append((keys[i],payload,hashlib.sha256(keys[i]+payload).digest()))
            except (TypeError,ValueError,AttributeError):continue
        try:
            if time.monotonic()-self.last_check>30:
                self.last_check=time.monotonic()
                self.writable=shutil.disk_usage(self.root).free>10*1024**3
            if writes and self.writable:
                with self.db:self.db.executemany("INSERT OR REPLACE INTO hits VALUES (?,?,?)",writes)
                self.stats["cache_writes"]=self.stats.get("cache_writes",0)+len(writes)
        except (sqlite3.Error,OSError):
            self.stats["cache_errors"]=self.stats.get("cache_errors",0)+1
        return rows
