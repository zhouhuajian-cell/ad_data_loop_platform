"""Independent RC15 geometry check and fixed-M training demand comparison."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from tsr32_fix import OUT, RUN, S, RAW, local, verified, write
from tsr_v3_demand import demand, scale
from rc11_metrics import iou

PIN = "5ddf7f0231f77a44aca5bbed25f2d9c5318700471e77a7d603d133a924e5e5c5"


def audit(rows):
    import importlib.util
    mod = local(RUN/"rc15-20261229/code/rc12_sign_data.py")
    verified(mod, "86b85a571923949022ed51e8fa57d7347153df3d53d219f95613ee11113441ad")
    spec = importlib.util.spec_from_file_location("rc15_xml", mod)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    labels = json.loads(local(S/"sign/cache/train.json").read_bytes())
    seen, frames = set(), defaultdict(list)
    by_country = defaultdict(Counter)
    for r in rows:
        i = r["index"]
        if i in seen or labels[i] != {k:r[k] if k!="box" else r["old_box"] for k in labels[i]}:
            raise ValueError("cache label drift")
        seen.add(i)
        frames[r["path"]].append(r)
    for path, group in frames.items():
        p = Path(path)
        if RAW not in p.parents:
            raise ValueError("unexpected path")
        root = ET.fromstring(verified(p.with_suffix(".xml"),group[0]["xml_sha"]))
        objects = [obj.attrib for obj in root.findall(".//TrafficSign/Object")
                   if obj.get("shape","").upper()=="TRIANGLE" and obj.get("labelType")=="POS"
                   and obj.get("isVirtualScene")=="false"]
        for r in group:
            corners = sorted(map(tuple, r["points"]))
            candidates = [a for a in objects if all(f"edgePts0{i}{k}" in a for i in range(3) for k in "XY")
                          and sorted(tuple(float(a[f"edgePts0{i}{k}"]) for k in "XY")
                                     for i in range(3)) == corners]
            if not any(list(model.sign_bounds(a))==r["box"] and
                       model.map_xml_object_to_class(a)==r["code"] for a in candidates):
                raise ValueError("independent triangle mismatch")
            c=by_country[r["country"]]
            c["n"]+=1
            c["below50"]+=int(iou(r["box"],r["old_box"])<.5)
            c["medium_or_near"]+=int(scale(r["box"])!="small")
            c["newly_above_24"]+=int(scale(r["box"])!="small" and scale(r["old_box"])=="small")
            c["eligible"]+=int(scale(r["box"])!="small" and r["code"]!="Other" and r["orientation"]=="up" and r["clear_front"])
    report=dict(countries=by_country, frames=len(frames), indices=len(seen), pin=PIN)
    print(json.dumps(report))
    write("audit.json", json.dumps(report,indent=2))


def compare(rows):
    baseline = demand(RUN)
    corrected = defaultdict(list)
    fixes = {r["index"]:r for r in rows}
    for i,t in enumerate(json.loads(local(S/"sign/cache/train.json").read_bytes())):
        if t["country"] in ("AT","CZ"):
            corrected[t["sha"]].append(fixes[i]["box"] if i in fixes else t["box"])
    old = {(r["country"],r["code"]):r for r in baseline["alignment"]}
    alignment = defaultdict(Counter)
    for item in json.loads(local(RUN/"rc18_20261230/locked/train_rc18.json").read_bytes()):
        if item["sha"] not in corrected:
            continue
        for box,code,*_ in item["gt"]:
            if scale(box)=="small":
                continue
            overlap=max(iou(box,b) for b in corrected[item["sha"]])
            alignment[item["country"],code].update(n=1,below50=int(overlap<.5),below95=int(overlap<.95))
    if any(old[k]["n"]!=v["n"] for k,v in alignment.items()) or set(old)!=set(alignment):
        raise ValueError("different GT population")
    baseline["old_alignment"]=baseline["alignment"]
    baseline["alignment"]=[dict(country=k[0],code=k[1],**v) for k,v in sorted(alignment.items())]
    baseline["geometry_pin"]=PIN
    for cc in ("AT","CZ"):
        print(cc,
              [[sum(d[k][f] for k in alignment if k[0]==cc) for f in ("n","below50","below95")] for d in (old,alignment)])
    write("demand.json",json.dumps(baseline,sort_keys=True))


if __name__=="__main__":
    import os
    if local(OUT)!=Path.cwd() or os.environ.get("CUDA_VISIBLE_DEVICES")!="-1":
        raise RuntimeError("local CPU only")
    records=[json.loads(row) for row in verified(OUT/"sources.jsonl",PIN).splitlines()]
    audit(records)
    compare(records)
