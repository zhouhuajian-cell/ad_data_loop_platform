"""Freeze real 2M video fragments for throughput and contiguous labelled runs for recall."""
from pathlib import Path
from collections import defaultdict,Counter
import argparse
import json
import sys
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked, PINS, sha
from tsr_rc5_detector import check_manifest, write
from tsr_country import digest


def groups(rows):
    streams=defaultdict(list)
    for row in rows:
        if row["split"]!="val" or row["kind"]!="full":
            continue
        path=Path(row["path"])
        try:
            stamp=float(path.stem)
        except ValueError:
            continue
        if 1e9<stamp<3e9:
            streams[(row["country"],str(path.parent))].append((stamp,row))
    for (cc,path),items in sorted(streams.items()):
        run=[]
        for t,row in sorted(items,key=lambda p:p[0]):
            if run and not 0<t-run[-1][0]<=.25:
                if len(run)>=2:
                    yield cc,sha(path.encode())+"-"+str(run[0][0]),run
                run=[]
            run.append((t,row))
        if len(run)>=2:
            yield cc,sha(path.encode())+"-"+str(run[0][0]),run


def prepare(rc4,v,out):
    sys.path.append("/opt/ad_mining")
    import vin_reader
    from tsr_rc3_road import first
    from tsr_geometry import bounds
    from xml.etree import ElementTree as ET
    data=rc4/"full-gt"
    manifest=check_manifest(data)
    seq=[]
    selected=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    for cc,key,items in groups(map(json.loads,checked(data,"manifest.jsonl",manifest["manifest_sha"]).splitlines())):
        for t,r in items:
            if selected[r["sha"]]["split"]!="val":
                raise ValueError("sequence leakage")
            gt=ET.fromstring(checked(v/"raw",Path(r["path"]).with_suffix(".xml"),r["xml_sha"]))
            gt=[dict(box=bounds(obj.attrib)) for obj in gt.findall(".//TrafficSign/Object")]
            if len(gt)!=r["boxes"]:
                raise ValueError("labels missing")
            seq.append(dict(country=cc,source=key,t=t,file=r["path"],sha=r["sha"],gt=gt))
    vin=[]
    for cc in ("BR","TH"):
        files=[r for r in map(json.loads,(rc4/cc/"index.jsonl").read_bytes().splitlines())
               if "error" not in r and r["split"]=="holdout"]
        count=0
        for r in sorted(files,key=lambda r:r["sha"]):
            path=Path(r["path"]).resolve(strict=True)
            path.relative_to("/mnt/logs_new")
            if "2m" not in str(path).lower() or "8m" in str(path).lower() or path.suffix.lower()!=".vin":
                raise ValueError("unexpected input")
            try:
                frames=vin_reader._scan(str(path))[:32]
                if len(frames)<32:
                    continue
                batch=[]
                with path.open("rb") as f:
                    for i,frame in enumerate(frames):
                        f.seek(frame.offset)
                        raw=f.read(frame.size)
                        if len(raw)!=frame.size or (i==0 and sha(raw)!=r["packet"]):
                            raise ValueError("recording drift")
                        if first(raw).shape[:2]!=(1080,1920):
                            raise ValueError("not a 2M stream")
                        batch.append((raw,frame))
            except (OSError,ValueError):
                continue
            for raw,frame in batch:
                file=sha(raw)+".h264"
                if not (out/file).exists():
                    (out/file).write_bytes(raw)
                vin.append(dict(country=cc,source=r["sha"],t=frame.ns/1e9,sha=sha(raw),file=file))
            count+=1
            if count==4:
                break
        if count!=4:
            raise ValueError("insufficient VIN recordings")
    if not seq:
        raise ValueError("no contiguous validation frames")
    write(out/"index.json",dict(video=vin,labelled=seq,source=manifest["manifest_sha"],
                                version="tsr-sequence-1",code=digest(Path(__file__))))
    print(len(vin),Counter(x["country"] for x in seq))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("rc4",type=Path)
    p.add_argument("v3",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    if a.output.name in ("",".",".."):
        raise ValueError("fresh local output required")
    root=local_root(a.output.parent)/a.output.name
    root.mkdir()
    prepare(local_root(a.rc4),local_root(a.v3),local_root(root))
