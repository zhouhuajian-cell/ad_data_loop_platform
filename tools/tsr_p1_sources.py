"""Build a verified P1 decision table and keep all P0 references immutable."""
import json
import os
import sys
import sqlite3
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import cv2
from tsr_p0_scan import atomic, read, digest, PLATFORM
from tsr_p0_manifest import make_frame
from tsr_p0_engine import checked_image, plain
from tsr_p1_track import link

BASE=Path("/data/tsr_p0_runs/ro-890de4a3-20261229")
JOB=BASE/"RO-890de4a3"
COUNTRY="RO"


def load_sources(folder, require_new=True):
    """Read the independent rescan and require identity with the frozen reference."""
    meta=read(folder/"snapshot.json")
    status=read(folder/"complete.json")
    original=read(BASE/"scan/complete.json")
    if meta["country"]!="RO" or status["counts"]!=original["counts"] or status["done"]!=24715:
        raise ValueError("RO cohort drift")
    if require_new and meta["id"]!=status["snapshot"]:
        raise ValueError("scan metadata drift")
    frames=[]
    for name,h in sorted(status["parts"].items()):
        raw=(folder/name).read_bytes()
        if h!=original["parts"][name] or digest(raw)!=h:
            raise ValueError("source evidence drift "+name)
        for row in json.loads(raw):
            if "hits" in row:
                frame=make_frame(row,"RO",meta["source_job"],meta["model"],meta["cut"],False)
                frames.append((frame,row["state"]))
    if len(frames)!=8187 or len({f["frame_id"] for f,_ in frames})!=8187:
        raise ValueError("missing or duplicate inputs")
    return frames


def baseline():
    receipt=read(JOB/"receipt.json")
    if receipt["package_name"]!="1143b7b88b494e83cad08002db35f3383a8e20adeff19e5dfcce9f6d9d0362ca":
        raise ValueError("P0 release drift")
    with closing(sqlite3.connect(JOB.joinpath("queue.db").as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
        records=[dict(json.loads(r),frame=json.loads(f)) for f,r in db.execute("SELECT frame,result FROM items ORDER BY seq")]
    if len(records)!=1948 or sum(r["status"]=="passed" for r in records)!=239:
        raise ValueError("P0 ledger mismatch")
    return {r["frame_id"]:r for r in records}


def source_index():
    cv2.setNumThreads(1)
    old=baseline()
    blocked=set(read(BASE/"suppress-samples.json"))
    if len(blocked)!=600:
        raise ValueError("suppression size")
    groups=defaultdict(list)
    for f,state in load_sources(BASE/"scan"):
        p=Path(f["path"])
        groups[(f["camera"],p.parent)].append(f)
    plan={}
    def run(pair):
        key,rows=pair
        path=Path('tracks')/(digest(str(key).encode())+'.json')
        if not path.exists():
            data=link(sorted(rows,key=lambda x:x["timestamp_ms"]),suppressed=blocked)
            atomic(path,data)
        return read(path)
    Path("tracks").mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as ex:
        for i,t in enumerate(ex.map(run,sorted(groups.items()))):
            plan.update(t)
            if not i%50:
                print("track progress",i,len(plan),flush=True)
    counts=Counter(t['track_id'] for t in plan.values())
    if any(t["track_id"] not in counts or t["track_size"]!=counts[t["track_id"]] for t in plan.values()):
        raise ValueError("track mismatch")
    print("tracks",len(plan),len(counts),Counter(counts.values()))
    atomic(Path("tracks.json"),plan)
    from tsr_p1_material import history
    hist=history([r for fid,r in old.items() if fid not in blocked])
    atomic(Path("history.json"),hist)


if __name__=="__main__":
    source_index()
