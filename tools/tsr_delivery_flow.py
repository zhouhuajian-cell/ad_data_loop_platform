"""Read camera files, verify source and destination signs, package only reviewable pairs.

This isolated worker has no production activation or external delivery capability.
"""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

import cv2
from PIL import Image
import torch
import perception_engine
from tsr_country import Release, country
from tsr_delivery_quality import screen
from tsr_delivery_audit import audit, save
from tsr_delivery_pack import build, _local
from tsr_production import simulate, usable, update_xml, verify_render
from tsr_rc3_trial import simulation_xml
from tsr_training_guard import training_lease
from tsr_v3_mine import free


def inputs(root):
    """No input-side caches. Prefer VIN over a paired AVI and 2M over 8M."""
    if "8m" in str(root).lower():
        raise ValueError("8M input excluded by camera policy")
    def fail(exc):
        raise exc
    for base,dirs,files in os.walk(root,onerror=fail):
        dirs[:]=sorted(d for d in dirs if "8m" not in d.lower() and d not in ("无用数据","废弃"))
        indexed={name.lower():name for name in files}
        for file in sorted(files):
            path=Path(base)/file
            if path.is_symlink() or "8m" in file.lower():
                continue
            if path.suffix.lower() in (".jpg",".png",".jpeg",".vin",".avi",".mp4"):
                # A damaged or empty VIN may fall back to its playable sidecar.
                siblings=[Path(base)/indexed[path.stem.lower()+ext] for ext in (".vin",".avi",".mp4")
                          if path.stem.lower()+ext in indexed and not (Path(base)/indexed[path.stem.lower()+ext]).is_symlink()]
                if path.suffix.lower() in (".vin",".avi",".mp4"):
                    if path==siblings[0]:
                        yield siblings
                else:
                    yield [path]


def frames(path,seconds):
    ext=path.suffix.lower()
    if ext in (".jpg",".jpeg",".png"):
        image=cv2.imread(str(path))
        if image is None:
            raise ValueError("unreadable image")
        yield 0,image
    elif ext==".vin":
        sys.path.append("/opt/ad_mining")
        import vin_reader
        from tsr_rc3_road import first
        stamp=path.stat()
        previous=None
        with path.open("rb") as stream:
            for f in vin_reader._scan(str(path)):
                if previous is not None and f.ns-previous<seconds*1e9:
                    continue
                if path.stat().st_mtime_ns!=stamp.st_mtime_ns:
                    raise OSError("source changed")
                stream.seek(f.offset)
                yield f.number,first(stream.read(f.size))
                previous=f.ns
    else:
        media=cv2.VideoCapture(str(path))
        try:
            if not media.isOpened():
                raise ValueError("video unavailable")
            fps=media.get(cv2.CAP_PROP_FPS)
            if not 0<fps<1000:
                raise ValueError("invalid FPS")
            step=max(1,round(seconds*fps))
            i=0
            while media.grab():
                if i%step==0:
                    ok,im=media.retrieve()
                    if not ok:
                        raise ValueError("decode failed")
                    yield i,im
                i+=1
        finally:
            media.release()


def read_group(files,interval,skipped):
    for file in files:
        count=0
        try:
            for idx,image in frames(file,interval):
                count+=1
                yield file,idx,image
            if count:
                return
            raise ValueError("no decoded frames")
        except (ValueError,OSError,cv2.error) as exc:
            skipped.append(dict(file=str(file),error=str(exc)[:200]))
            if count:
                return


def produce(root,source,manifest,cc,limit,interval,per_class):
    """Limit is a runtime budget. Missing classes remain visible at every stop."""
    if not 0<interval<=3600 or limit<1 or per_class<1:
        raise ValueError("invalid sample/target parameters")
    source=Path(source).resolve(strict=True)
    root=_local(Path(root))
    if source==root or source in root.parents or not source.is_dir():
        raise ValueError("separate input directory and new local output required")
    if country(source,cc)!=cc:
        raise ValueError("country mismatch")
    manifest=Path(manifest).resolve(strict=True)
    release=Release(manifest,manifest.parent.name,evaluation=True)
    if cc not in release.data["routes"]:
        raise ValueError("no validated country model bundle")
    root.mkdir(parents=True,exist_ok=False)
    inventory=audit(manifest)
    save(inventory,root/"preflight")
    status=inventory["countries"][cc]
    if status["head"]!="ok" or status["detector"]!="ok":
        raise ValueError("incomplete country route")
    ready={row["code"] for row in inventory["rows"] if row["country"]==cc and row["simulation_ready"]}
    targets={row["code"] for row in inventory["rows"] if row["country"]==cc and
             row["asset"]=="ok" and row["classified"] and row["code"]!="Other"}
    issued=Counter()
    fails=Counter()
    seen=set()
    positives=Counter()
    encoded=set()
    skipped=[]
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    torch.cuda.set_per_process_memory_fraction(.42)
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    miner=perception_engine.traffic_sign_miner(dict(expand=False,confidence=.35))
    miner.release=release

    def detect(bgr):
        if free()<2400:
            raise RuntimeError("insufficient GPU reserve")
        return miner.match([Image.fromarray(bgr[:,:,::-1])],cc,verification=True)[0]

    def done():
        return len(seen)>=limit or all(issued[t]>=per_class for t in targets)

    def samples():
        for group in inputs(source):
            if done():
                break
            if any(country(file,cc)!=cc for file in group):
                raise ValueError("source country changed")
            stream=read_group(group,interval,skipped)
            while not done():
                try:
                    file,idx,image=next(stream)
                except StopIteration:
                    break
                stamp=hashlib.sha256(image.tobytes()).hexdigest()
                if stamp in seen:
                    continue
                seen.add(stamp)
                hits=detect(image)
                positives.update(h["fine_code"] for h in hits if usable(h))
                success=False
                for index,hit in enumerate(hits):
                    if not usable(hit):
                        continue
                    # These are the only conservative source-shape mappings in this trial.
                    if hit["fine_code"] in ("max_speed","Ban_NoEntry","Ban_NoPass","Ban_Overtaking","Ban_Turn","Ban_TurnLeft","Ban_TurnRight"):
                        shape="circle"
                    elif hit["fine_code"] in ("Warning_Child","Warning_ConstructionSign","Warning_SideWalk") and cc in ("AT","DE","CZ","SK","RU"):
                        shape="triangle"
                    else:
                        fails["unsupported source shape"]+=1
                        continue
                    for target in sorted(targets,key=lambda t:(issued[t],t)):
                        if issued[target]>=per_class or target==hit["fine_code"]:
                            continue
                        try:
                            result,record=simulate(release,image,hits,index,target,shape)
                            jpeg,record=verify_render(result,record,detect)
                            record=screen(image,jpeg,record)
                        except ValueError as exc:
                            fails[str(exc)]+=1
                            continue
                        xml=update_xml(simulation_xml(image),0,record)
                        record.update(jpeg_sha256=hashlib.sha256(jpeg).hexdigest(),
                                      xml_sha256=hashlib.sha256(xml).hexdigest())
                        if record["jpeg_sha256"] in encoded:
                            fails["duplicate render"]+=1
                            continue
                        encoded.add(record["jpeg_sha256"])
                        issued[target]+=1
                        yield dict(source=str(file),source_frame=idx,source_sha=stamp,record=record,jpg=jpeg,xml=xml)
                        success=True
                        break
                    if success:
                        break
            if hasattr(stream,"close"):
                stream.close()

    records=iter(samples())
    initial=next(records,None)
    package=None
    if initial is not None:
        from itertools import chain
        package=build(root/"review",chain([initial],records),release,cc)
        if not package["review_only"]:
            raise ValueError("unapproved release")
    counts=Counter(package["coverage"] if package else {})
    report=dict(state="REVIEW_ONLY",release=release.pin,country=cc,scanned=len(seen),
                annotation_scope="simulation-target-only",
                stop_reason=("no compatible assets" if not targets else
                             "quota" if all(counts[t]>=per_class for t in targets) else
                             "budget" if len(seen)>=limit else "exhausted"),
                source_digest="sha256(decoded BGR bytes)",interval_seconds=interval,attempt_failures=fails,
                source_classes=positives,unsupported_sources=skipped,pack=package,
                classes=[dict(code=t,requested=per_class if t!="Other" else None,staged=counts[t],
                              gap=max(0,per_class-counts[t]) if t!="Other" else None,
                              candidate_available=t in targets,simulation_ready=t in ready) for t in release.classes])
    (root/"delivery.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("source",type=Path)
    cli.add_argument("manifest",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--country",required=True)
    cli.add_argument("--limit",type=int,default=100)
    cli.add_argument("--seconds",type=float,default=1.)
    cli.add_argument("--per-class",type=int,default=1)
    args=cli.parse_args()
    with training_lease():
        result=produce(args.output,args.source,args.manifest,args.country,args.limit,args.seconds,args.per_class)
        print(result["state"],result["scanned"],result["pack"])
