"""Offline scoring only. Do not import from the search path."""
import json
from pathlib import Path
import scene_lidar

assert Path.cwd()==scene_lidar.local_experiment()
labels={t["uid"]:t for t in map(json.loads,open("expanded.jsonl"))}
rows=list(map(json.loads,open("tiles.jsonl")))
assert len(rows)==len(labels)==3146 and set(labels)=={r[0] for r in rows}
valid=[r for r in rows if labels[r[0]]["valid"]==5]
print("available",len(valid),"excluded",len(rows)-len(valid))
for name,selected in [
        ("camera",lambda r:r[1]),
        ("tiles",lambda r:r[2]),
        ("small",lambda r:r[1] or (r[2] and len({d["frame"] for t in r[4] for d in t
                                              if d["box"][3]-d["box"][1]<=.08})>=2))]:
    for group,sample in (("all",valid),("second_half", [r for r in valid if r[0][0] in "89abcdef"])):
        truth={r[0] for r in sample if labels[r[0]]["crowd"]>=2}
        hit={r[0] for r in sample if selected(r)}
        tp=len(truth&hit)
        print(name,group,len(sample),tp,len(hit-truth),len(truth-hit),round(tp/len(hit),4),round(tp/len(truth),4))
