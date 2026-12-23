"""Read-only scene retrieval from existing Clip detections. No inference or label writes."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlencode
import zlib

import clip_evidence as clip
from perception_scenarios import TITLES, VERSION, candidates


def replay(database, limit, project=None, code=None):
    sql = """SELECT c.id,c.project,e.evidence,e.confirmed FROM evidence_records e
             JOIN clips c ON c.id=e.id AND c.src_hash=e.source_hash
             WHERE c.active=1 AND e.evidence IS NOT NULL"""
    params = []
    if project:
        sql += " AND c.project=?"
        params.append(project)
    sql += " ORDER BY e.rowid DESC LIMIT ?"
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    counts, conditions = Counter(), Counter()
    items = []
    scanned = frame_count = skipped = 0
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
        for uid, name, payload, labels in db.execute(sql, [*params, limit]):
            frames = json.loads(zlib.decompress(payload))["detection"]["frames"]
            if not frames or not all(f.get("readable") for f in frames):
                skipped += 1
                continue
            scanned += 1
            frame_count += len(frames)
            time = clip.time_label(clip.distinct_frames(frames))
            weather = json.loads(labels or "{}").get("weather", [])
            conditions.update([time or "时段未知", *weather])
            tracks = clip.tracks(frames, clip.object_detections)
            found = candidates(tracks, time)
            seen = set()
            for hit in found:
                if (code and code != hit["code"]) or hit["code"] in seen:
                    continue
                seen.add(hit["code"])
                counts[hit["code"]] += 1
                query = urlencode(dict(tab="clips", project=name, id=uid, frame=hit["frames"][0]))
                items.append(dict(hit, uid=uid, project=name, time=time, weather=weather,
                                  url="/v2/cleaning?" + query))
    return dict(version=VERSION, clips=scanned, frames=frame_count, skipped=skipped,
                counts=counts, conditions=conditions, candidates=items)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default="/data/avsynth/state/clip_flow/clips.db")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--project")
    parser.add_argument("--code", choices=TITLES)
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error("limit must be positive")
    print(json.dumps(replay(args.database, args.limit, args.project, args.code), ensure_ascii=False))
