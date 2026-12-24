"""Check query equivalence with uncached track processing on a held-out inventory."""
from pathlib import Path
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import clip_evidence
from scene_mining import SceneIndex, _revision, _unpack
from perception_scenarios import candidates, contextual
from perception_validation import digest


def inventory(index):
    groups=set()
    frames=set()
    for uid, in index.db.execute("select uid from clips"):
        r=index.get(uid)
        if not r["group"]:
            raise ValueError("unknown video")
        groups.add(r["group"])
        frames.update(f["source_sha256"] for f in r["frames"] if f.get("source_sha256"))
    if not frames:
        raise ValueError("empty split")
    return groups,frames


def check(db,train,test):
    for a,b in zip(inventory(train),inventory(test)):
        if a & b:
            raise ValueError("shared video or frame")
    baseline=Counter()
    replay=Counter()
    def key(uid,item):
        return uid,item["code"],tuple(item["frames"]),tuple(item["tracks"])
    for uid, in test.db.execute("SELECT uid FROM clips"):
        src=db.execute("""SELECT e.evidence,e.confirmed,e.context FROM evidence_records e
                     JOIN clips c USING(id) WHERE c.active=1 AND e.id=? AND c.src_hash=e.source_hash""",
                     (uid,)).fetchone()
        snapshot=test.get(uid)
        if not src or _revision(src)!=snapshot["revision"]:
            raise ValueError("stale evidence")
        labels=json.loads(src["confirmed"])
        ctx=_unpack(src["context"]) if src["context"] else {}
        t=(labels.get("time") or [None])[0]
        frames=_unpack(src["evidence"])["detection"]["frames"]
        tracks=clip_evidence.tracks(frames,clip_evidence.object_detections)
        for item in candidates(tracks,t)+contextual(tracks,ctx,t,labels):
            baseline[key(uid,item)]+=1
        for item in snapshot["presets"]:
            replay[key(uid,item)]+=1
    return dict(clips=test.db.execute("SELECT count(*) FROM clips").fetchone()[0],
                heldout_frames=len(inventory(test)[1]),baseline=sum(baseline.values()),
                cached=sum(replay.values()),added=sum((replay-baseline).values()),
                removed=sum((baseline-replay).values()),baseline_sha=digest(sorted(baseline.elements())),
                replay_sha=digest(sorted(replay.elements())),ground_truth=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("source","development","test"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    with closing(sqlite3.connect(a.source.resolve().as_uri()+"?mode=ro",uri=True)) as source, \
            closing(SceneIndex(a.development)) as dev,closing(SceneIndex(a.test)) as test:
        source.row_factory=sqlite3.Row
        result=check(source,dev,test)
        print(json.dumps(result))
        raise SystemExit(int(bool(result["added"] or result["removed"])))

