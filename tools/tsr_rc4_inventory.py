"""Report original XML coverage separately from trained labels and approved assets."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from tsr_rc4_tiles import PINS, checked, inventory, COUNTRIES
from tsr_rc3_local import local_root
from tsr_country import canonical, taxonomy, digest


def coverage(v,classes):
    import train_per_country_heads as mapper
    inventory(v)
    selected=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    ids={name:key for name,key,_ in map(json.loads,checked(v,"copies.jsonl",PINS["copies.jsonl"]).splitlines())}
    counts=Counter()
    groups=defaultdict(set)
    frames=Counter()
    ignored=Counter()
    for row in selected.values():
        cc=row["country"]
        part=row["split"]
        frames[cc,part]+=1
        path=Path(row["path"]).with_suffix(".xml")
        xml=ET.fromstring(checked(v/"raw",path,ids[path.as_posix()]))
        for obj in xml.findall(".//TrafficSign/Object"):
            if obj.get("labelType","").upper()!="POS" or obj.get("isVirtualScene","false").lower()!="false":
                ignored["excluded"]+=1
                continue
            label=canonical(mapper.map_xml_object_to_class(obj.attrib))
            if label not in classes:
                ignored[str(label)]+=1
                continue
            counts[cc,label,part]+=1
            groups[cc,label,part].add(str(path.parent))
    data=[]
    for cc in COUNTRIES:
        for code in classes:
            row=dict(country=cc,code=code)
            for split in ("train","val"):
                row[split]=counts[cc,code,split]
                row[split+"_groups"]=len(groups[cc,code,split])
            data.append(row)
    return dict(version="inventory-rc4-1",mapper=digest(Path(mapper.__file__)),pins=PINS,rows=data,
                frames={cc:{s:frames[cc,s] for s in ("train","val")} for cc in COUNTRIES},ignored=ignored)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("v3",type=Path)
    cli.add_argument("taxonomy",type=Path)
    cli.add_argument("out",type=Path)
    args=cli.parse_args()
    dest=local_root(args.out.parent)/args.out.name
    result=coverage(local_root(args.v3),taxonomy(args.taxonomy))
    with dest.open("x") as fp:
        json.dump(result,fp,indent=2)
    print(result["frames"],result["ignored"])
