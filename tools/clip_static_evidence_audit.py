#!/usr/bin/env python3
"""Audit stored static evidence support without changing labels or evidence."""
import json, os, sqlite3, zlib
from pathlib import Path

db=Path(os.environ.get('CLIP_FLOW_DIR','/data/avsynth/state/clip_flow'))/'clips.db'
c=sqlite3.connect('file:'+str(db)+'?mode=ro',uri=True,timeout=30)
counts=dict(clips=0,labels=0,mismatched_frame_lists=0,one_accepted_frame=0,zero_accepted_frames=0)
for (blob,) in c.execute("""SELECT e.context FROM evidence_records e JOIN clips c USING(id)
    JOIN evidence_queue q USING(id) WHERE c.active=1 AND e.source_hash=c.src_hash
    AND e.context IS NOT NULL AND q.state='done' AND q.context_state='done'"""):
    context=json.loads(zlib.decompress(blob))
    marker=context.get('static_obstacle_observations') or {}
    observations=marker.get('observations') or []
    if not observations:continue
    counts['clips']+=1
    for item in observations:
        counts['labels']+=1
        accepted={b.get('frame_index') for b in item.get('boxes',[]) if b.get('frame_index') is not None}
        listed=set(item.get('actual_frame_indices') or [])
        if not accepted:counts['zero_accepted_frames']+=1
        if len(accepted)==1:counts['one_accepted_frame']+=1
        if accepted!=listed:counts['mismatched_frame_lists']+=1
print(json.dumps(counts,ensure_ascii=False))
