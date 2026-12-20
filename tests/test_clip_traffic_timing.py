import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import clip_evidence as evidence
import clip_traffic_rules as traffic


def test_overtake_requires_real_timestamps(monkeypatch):
    boxes=[[.1+i*.025,.35+i*.01,.3-i*.005,.85-i*.025] for i in range(8)]
    track=[dict(frame=i,box=b,label='小车') for i,b in enumerate(boxes)]
    monkeypatch.setattr(evidence,'tracks',lambda frames,selector:[track])
    monkeypatch.setattr(evidence,'track_label',lambda track:'小车')
    clip={'frames':[{} for _ in boxes]}
    assert traffic.overtaking(clip) == []
    assert traffic.overtaking(clip,[i*.1 for i in range(8)]) == []
    events=traffic.overtaking(clip,[i*1.0 for i in range(8)])
    assert events and 3<=events[0]['proof']['elapsed_seconds']<=15
    assert not events[0]['verified']
