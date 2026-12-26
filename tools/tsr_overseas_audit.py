"""Audit all paired overseas sign annotations and compare legacy versus polygon bounds."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
if __package__:
    from .tsr_geometry import bounds
else:
    from tsr_geometry import bounds


def inspect(path):
    c=Counter(pairs=1)
    try:
        tree=ET.parse(path)
    except (OSError, ET.ParseError):
        c["unreadable"]=1
        return c
    sign=tree.find(".//TrafficSign")
    if sign is None:
        c["missing_node"]=1
        return c
    objects=sign.findall("Object")
    if not objects:
        c["empty_node"]=1
    for o in objects:
        a=o.attrib
        c["objects"]+=1
        c["label_"+a.get("labelType","?")]+=1
        try:
            x,y,r,b=bounds(a)
            if min(r-x,b-y)<8:
                c["small"]+=1
                continue
            c["eligible"]+=1
            w=float(a["edgePts01X"])-float(a["edgePts00X"])
            h=float(a["edgePts01Y"])-float(a["edgePts00Y"])
            if min(w,h)<8:
                c["legacy_drop"]+=1
            elif w*h<.8*(r-x)*(b-y):
                c["legacy_tight"]+=1
                c["tight_"+a.get("shape","?")]+=1
        except (ValueError,KeyError):
            c["invalid"]+=1
    return c


def fail(exc):
    raise exc


def audit(root,out):
    with ThreadPoolExecutor(6) as pool, out.open("x",encoding="utf8") as report:
        for batch in sorted(p for p in root.iterdir() if p.is_dir()):
            m=re.search(r"[_-]([A-Z]{2})(?:[_-]|$)",batch.name)
            cc=m[1] if m else "unknown"
            c=Counter()
            paths=[]
            for base,_,files in os.walk(batch,onerror=fail):
                xml={Path(f).stem:f for f in files if f.lower().endswith(".xml")}
                jpg={Path(f).stem for f in files if f.lower().endswith(".jpg")}
                c.update(xml=len(xml),jpg=len(jpg))
                paths.extend(Path(base)/xml[k] for k in jpg & xml.keys())
            for part in pool.map(inspect,paths):
                c.update(part)
            print(json.dumps(dict(batch=batch.name,country=cc,simulation="sim" in batch.name.lower(),
                                  counts=c),ensure_ascii=False),file=report,flush=True)


if __name__=="__main__":
    audit(Path(sys.argv[1]),Path(sys.argv[2]))
