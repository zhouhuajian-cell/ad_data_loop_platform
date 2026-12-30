"""Optional read-only semantic review attached to result display, never to labels."""
import json,re
from pathlib import Path

def review(job):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,150}",job):return {}
    p=Path("/data/avsynth/state/tsr_display")/(job+".json")
    try:
        if not p.is_file() or p.is_symlink() or p.stat().st_size>8_000_000:return {}
        data=json.loads(p.read_bytes())
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}

def attach(labels,annotation,objects):
    key=annotation.get("render_sha256")
    if not key or not isinstance(key,str):return
    reviewed=labels.get(key)
    if not isinstance(reviewed,list) or len(reviewed)!=len(objects):return
    for obj,r in zip(objects,reviewed):
        if not isinstance(obj,dict) or not isinstance(r,dict):continue
        if obj.get("bbox")!=r.get("bbox") or obj.get("material")!=r.get("material"):continue
        obj["display_source"]=str(r.get("source") or "")[:64]
        obj["display_target"]=str(r.get("target") or "")[:64]
        obj["display_mismatch"]=bool(r.get("mismatch"))
