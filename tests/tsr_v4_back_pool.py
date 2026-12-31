"""Build an isolated RO back-only review manifest from a completed pinned replay."""
from collections import Counter
import json
from pathlib import Path
import sys

from tsr_country import digest
from tsr_mining import iou
from tsr_v4_backs import build_pool, publish
from tsr_v4_train import read


def build(v,run,job):
    manifest=Path((run/"candidate.txt").read_text())
    pin=manifest.parent.name
    audit=run/"review"/pin
    if digest(manifest)!=pin or read(audit/"diagnostic.json")["release"]!=pin:
        raise ValueError("finished release required")
    rows={r["sha256"]:r for r in read(job/"rows.json")}
    refs=read(v/"ro-diagnostic.json")
    buckets=Counter()
    used=set()
    def inputs():
        with (audit/"ro.jsonl").open() as f:
            for line in f:
                key,raw=json.loads(line)
                if key in used or key not in refs or refs[key]["path"]!=rows[key]["path"]:
                    raise ValueError("unexpected source")
                used.add(key)
                buckets.update(t["decision"] for t in raw)
                if any(t["decision"]=="back" for t in raw):
                    yield dict(rows[key],hits=raw)
    pool=build_pool(inputs(),country="RO",release=pin,job=job.name,folder=job)
    if used!=set(refs):
        raise ValueError("incomplete replay")
    stats=dict(decisions=buckets,frames=pool["count"],boxes=pool["box_count"],release=pin)
    if pool["count"]:
        path=publish(pool,audit/"isolated-pools")
        stats.update(pool_id=pool["pool_id"],sha256=digest(path))
    breakdown=Counter()
    for item in pool["items"]:
        for hit in item["boxes"]:
            overlap,kind=max(((iou(hit["box"],obj["box"]),obj["kind"])
                              for obj in refs[item["sha256"]]["refs"]),default=(0,"unpaired"))
            breakdown[kind if overlap>=.5 else "unpaired"]+=1
    stats["old_matches"]=breakdown
    (audit/"pool-summary.json").write_text(json.dumps(stats,indent=2))
    print(stats)


if __name__=="__main__":
    build(Path(sys.argv[1]),Path.cwd(),Path(sys.argv[2]))
