"""Presentation order only. Candidate files and the inference contract stay unchanged."""
from contextlib import closing
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
import math
import re
import sqlite3
import struct

ORDERS=("score_desc","score_asc","time_asc","time_desc","priority")
CACHE=Path("/data/avsynth/state/mining-timestamps.sqlite3")
EPOCH=datetime(1970,1,1)
REF="/.ad-ref-v1/"


def validate(value):
    if value not in ORDERS:
        raise ValueError("无效的排序方式")
    return value


def number(x):
    return x if type(x) in (int,float) and math.isfinite(x) else None


def score_key(value,order,level,uid):
    x=number(value)
    return (level if order=="priority" else 0,x is None,
            (x or 0)*(1 if order=="score_asc" else -1),uid)


def epoch(value):
    """Normalize Unix seconds, milliseconds, microseconds or nanoseconds."""
    try:
        n=Decimal(str(value))
        if not n.is_finite():return None
        for factor in (1,1000,1000000,1000000000):
            if 946684800*factor<=n<4102444800*factor:
                return int(n*1000000000/factor)
    except (InvalidOperation,ValueError):
        pass
    return None


@lru_cache(maxsize=8192)
def filename_time(path):
    name=Path(path).stem
    for val in re.findall(r"(?<!\d)(\d{10}(?:\.\d+)?|\d{13}|\d{16}|\d{19})(?!\d)",name):
        t=epoch(val)
        if t is not None:return t
    match=re.search(r"(?<!\d)(20\d{6})[_-]?(\d{6})(?!\d)",name)
    if match:
        try:return int((datetime.strptime("".join(match.groups()),"%Y%m%d%H%M%S")-EPOCH).total_seconds())*10**9
        except ValueError:pass
    return None


def natural(text):
    return tuple((1,int(v)) if v.isdigit() else (0,v.casefold()) for v in re.split(r"(\d+)",text))


def source_ref(path):
    src,_,tail=str(path).replace("\\","/").partition(REF)
    parts=tail.split("/")
    return src,parts[0],int(parts[1]) if len(parts)>1 and parts[1].isdigit() else None


class Timeline:
    def __init__(self,cache=CACHE):
        self.cache=cache
        self.times={}
        self.missing=set()

    def preload(self,refs):
        needed={(src,stamp) for src,stamp,_ in refs if src.lower().endswith(".vin") and stamp}
        if needed and self.cache.is_file():
            with closing(sqlite3.connect(self.cache.resolve().as_uri()+"?mode=ro",uri=True,timeout=1)) as db:
                for src,stamp in needed:
                    row=db.execute("SELECT times FROM timeline WHERE path=? AND stamp=?",(src,stamp)).fetchone()
                    if row:self.times[src,stamp]=row[0]
        self.missing=needed-self.times.keys()

    def key(self,ref,uid,timestamp=None,start=None):
        src,stamp,index=ref
        t=epoch(timestamp)
        buf=self.times.get((src,stamp))
        if t is None and buf and index is not None and 0<=index<len(buf)//8:
            t=epoch(struct.unpack_from("<Q",buf,index*8)[0])
        if t is None and epoch(start) is not None:
            t=epoch(start)
        pos=index if index is not None else number(start) or 0
        if t is not None:
            dt=EPOCH+timedelta(microseconds=t//1000)
            caption=dt.isoformat(" ",timespec="milliseconds")+" UTC"
            return (0,t,(),pos,uid),caption
        t=filename_time(src)
        if index is not None:
            caption=Path(src).name+" · 帧号 "+str(index)
        elif start is not None:
            caption=Path(src).name+" · "+format(pos,".3f")+" 秒"
        else:
            caption=Path(src).name
        return (int(t is None),t or 0,natural(Path(src).name),pos,src,uid),caption


def classify(hits):
    if any(h.get("priority") and not h.get("weak_context") for h in hits):
        return 0,"优先复核"
    if any(h.get("expanded") or str(h.get("source","")).startswith("road-feedback-") for h in hits):
        return 1,"扩展匹配"
    return 2,"补充复核" if any(h.get("priority") is False for h in hits) else "普通候选"


def frames(items,order,label="",clock=None):
    validate(order)
    timed=order.startswith("time_")
    if timed:
        clock=clock or Timeline()
        clock.preload(source_ref(r["path"]) for r in items)
    ordered=[]
    for r in items:
        if label in ("OTHER","Other") and any(h["label"] not in ("Other","OTHER") for h in r["hits"]):
            continue
        hits=[h for h in r["hits"] if not label or h["label"]==label]
        if not hits:continue
        level,kind=classify(hits)
        values=[h["score"] for h in hits if number(h.get("score")) is not None]
        score=number(r.get("score"))
        if values and (label or score is None):
            score=max(values)
        entry=dict(r,display_score=score,review_kind=kind)
        if timed:
            ref=source_ref(r["path"])
            key,entry["capture_time"]=clock.key(ref,r["sha256"],r.get("timestamp_ns") or r.get("timestamp"))
        else:
            key=score_key(score,order,level,r["sha256"])
        ordered.append((key,entry))
    return [r for _,r in sorted(ordered,key=lambda pair:pair[0],reverse=order=="time_desc")]
