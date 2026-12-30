"""CPU-only, paired stress variants for one-sign-per-image Clean2D studies.

Run: python -B tools/tsr_v3_hard.py NEW_DIR ROOT/result.jsonl [EXTRA/result.jsonl] --limit 12
No inferred approvals. An unrecognizable crop retains its location but has null code/number.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import cv2
import numpy as np

if __package__:
    from .rc12_sign_data import map_xml_object_to_class, reading, sign_bounds
    from .tsr_sim_qc3 import _local, _decode, _box
else:
    from rc12_sign_data import map_xml_object_to_class, reading, sign_bounds
    from tsr_sim_qc3 import _local, _decode, _box

VARIANTS = ("small", "low_light", "backlight", "occlusion")
VERSION = "paired-stress-v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dump(row):
    return json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"


def sources(files):
    seen = set()
    for path in files:
        path = _local(path)
        lines = path.read_bytes().splitlines()
        qc = path.with_name("qc.jsonl")
        audit = _local(qc).read_bytes().splitlines() if qc.exists() else None
        if audit is not None and len(lines) != len(audit):
            raise ValueError("incomplete parent QC")
        for i, line in enumerate(lines):
            row = json.loads(line)
            if row.get("research_only") is not True:
                raise ValueError("expected an offline research ledger")
            if audit is not None:
                check = json.loads(audit[i])
                if any(check[k] != row[k] for k in ("sha","output_sha","code","country","box")):
                    raise ValueError("parent QC alignment")
                if check["accepted"] is not True:
                    continue
            if row["output_sha"] in seen:
                raise ValueError("duplicate simulation")
            seen.add(row["output_sha"])
            yield row, dict(parent_manifest=str(path), parent_line=i+1,
                            parent_record_sha=digest(line), parent_idx=row["idx"],
                            parent_qc="passed" if audit is not None else "not_provided")


def originals(row):
    original = _local(row["original"])
    real = _decode(original, row["sha"])
    sim = _decode(_local(row["path"]), row["output_sha"])
    xml = _local(original.with_suffix(".xml")).read_bytes()
    if digest(xml) != row["xml_sha"] or real.shape != sim.shape:
        raise ValueError("source XML or image alignment")
    if digest(_local(row["template"]).read_bytes()) != row["asset_sha"]:
        raise ValueError("template changed")
    _box(row["box"], sim)
    src = _box(row["src_box"], real)
    labels = []
    for obj in ET.fromstring(xml).findall(".//TrafficSign/Object"):
        attrs = obj.attrib
        if attrs.get("labelType") != "POS" or attrs.get("isVirtualScene") != "false":
            continue
        box = _box(list(sign_bounds(attrs)), real)
        target = max(abs(x-y) for x,y in zip(src,box)) < .05
        code = map_xml_object_to_class(attrs)
        clear = attrs.get("definition") == "obvious" and attrs.get("isCovered") == "Level0"
        if target and (not clear or code != row["source_code"]):
            raise ValueError("source annotation disagrees")
        labels.append(dict(box=box, code=code, number=reading(attrs,code),
                           clear=clear, target=target))
    if sum(x["target"] for x in labels) != 1:
        raise ValueError("missing or ambiguous source box")
    return real, sim, labels


def transform(pair, box, variant):
    """Apply exactly the same spatial, exposure and occluder parameters to both views."""
    h,w = pair[0].shape[:2]
    x,y,r,b = box
    params = dict(scale=[1.,1.], occluder=None)
    if variant == "small":
        # Preserve scene geometry by resizing the whole image, never shrinking a sign in place.
        ratio = min(.8, 26/min(r-x,b-y))
        size = (max(1,round(w*ratio)),max(1,round(h*ratio)))
        params["scale"] = [size[0]/w,size[1]/h]
        return [cv2.resize(im,size,interpolation=cv2.INTER_AREA) for im in pair], params
    if variant == "low_light":
        params.update(exposure_ev=-2., gamma=2.2)
        lut = np.rint(np.arange(256)*2**(-2/2.2)).astype("uint8")
        return [cv2.LUT(im,lut) for im in pair], params
    if variant == "backlight":
        # Broad off-axis veiling light and global underexposure, not a relit 3D scene.
        yy,xx = np.ogrid[:h,:w]
        cx,cy = (x+r)/2, max(0,y-.12*h)
        sigma = .22*h
        params.update(light=[cx,cy], sigma=sigma, peak=.55, gain=.72)
        alpha = (.55*np.exp(-((xx-cx)**2+(yy-cy)**2)/(2*sigma**2))).astype("f")[:,:,None]
        return [np.rint(im*(.72*(1-alpha))+alpha*255).astype("uint8") for im in pair], params
    if variant != "occlusion":
        raise ValueError("unknown variant")
    # A foreground post runs through the scene, including any neighbouring signs.
    left,right = max(0,round(x-.05*(r-x))),round(x+.16*(r-x))
    params["occluder"] = [left,0,right,h]
    result = []
    post = np.linspace(56,91,right-left,dtype="uint8")[None,:,None]
    for im in pair:
        copy = im.copy()
        copy[:,left:right] = post
        result.append(copy)
    return result, params


def annotation(label, image, params):
    sx,sy = params["scale"]
    box = [round(v*k,4) for v,k in zip(label["box"],[sx,sy,sx,sy])]
    x,y,r,b = map(round,box)
    short = min(r-x,b-y)
    visible = 1.
    blocked = False
    if params["occluder"]:
        l,_,u,_ = params["occluder"]
        visible -= max(0,min(r,u)-max(x,l))/max(1,r-x)
        blocked = l < x+.8*(r-x) and u > x+.2*(r-x)
    # Only an optical proxy. No OCR or human semantic validation is implied.
    contrast = 0.
    if short >= 8:
        dx,dy=round(.2*(r-x)),round(.2*(b-y))
        crop = cv2.cvtColor(image[y+dy:b-dy,x+dx:r-dx],cv2.COLOR_BGR2GRAY)
        lo,hi = np.percentile(crop,[5,95])
        contrast = float(hi-lo)
    reasons = []
    if not label["clear"] or label["code"] in (None,"Hard_recog","Other"):
        reasons.append("source_uncertain")
    speed = label["code"] == "max_speed"
    if short < (32 if speed else 24):
        reasons.append("size")
    if speed and not label["number"]:
        reasons.append("unknown_number")
    if visible < .80 or blocked:
        reasons.append("occluded")
    if contrast < 36:
        reasons.append("contrast")
    return dict(box=box, target=label["target"], recognizable=not reasons,
                code=None if reasons else label["code"], number=None if reasons else label["number"],
                visible_fraction=round(visible,4), contrast=round(contrast,2), hold=reasons)


def store(image, dest):
    ok, encoded=cv2.imencode(".jpg",image,[cv2.IMWRITE_JPEG_QUALITY,95])
    if not ok:
        raise ValueError("JPEG encoding failed")
    raw=encoded.tobytes()
    with dest.open("xb") as out:
        out.write(raw)
    return cv2.imdecode(encoded,1),digest(raw)


def generate(out, files, limit=None):
    out = _local(out)
    if limit is not None and limit <= 0:
        raise ValueError("limit must be positive")
    out.mkdir()
    frames=out/"frames"
    frames.mkdir()
    counts,visible=Counter(),Counter()
    n=0
    with (out/"all.tmp").open("x",encoding="utf8") as full, (out/"visible.tmp").open("x",encoding="utf8") as keep:
        for row, binding in sources(files):
            real,sim,labels=originals(row)
            n+=1
            for variant in VARIANTS:
                images,params = transform((real,sim),row["box"],variant)
                stem=f"{n:05d}-{variant}"
                a=frames/(stem+"-reference.jpg")
                b=frames/(stem+".jpg")
                ref,sha=store(images[0],a)
                test,output_sha=store(images[1],b)
                source=[annotation(v,ref,params) for v in labels]
                updated=[annotation(dict(v,box=row["box"],code=row["code"],number=row.get("number"))
                                    if v["target"] else v,test,params) for v in labels]
                src=next(v for v in source if v["target"])
                tgt=next(v for v in updated if v["target"])
                record=dict(binding, **tgt, idx=stem, variant=variant, transform=params,
                            path=str(b), output_sha=output_sha, original=str(a), sha=sha,
                            parent_sha=row["sha"],parent_output_sha=row["output_sha"],
                            parent_xml_sha=row["xml_sha"],parent_renderer=row["renderer"],
                            template=row["template"],asset_sha=row["asset_sha"],
                            country=row["country"],group=row["group"],source_code=src["code"],
                            src_box=src["box"],size=[test.shape[1],test.shape[0]],
                            source_labels=source,labels=updated, expected_code=row["code"],
                            renderer=VERSION, research_only=True, training_eligible=False,
                            delivery_eligible=False, needs_review=True)
                line=dump(record)
                full.write(line)
                counts[variant]+=1
                if tgt["recognizable"]:
                    keep.write(line)
                    visible[variant]+=1
            if limit and n>=limit:
                break
    if not n:
        raise ValueError("no candidate sources")
    summary=dict(sources=n, variants=dict(counts), visible={k:visible[k] for k in VARIANTS},
                 total=sum(counts.values()),held=sum(counts.values())-sum(visible.values()),version=VERSION)
    (out/"visible.tmp").rename(out/"visible.jsonl")
    (out/"all.tmp").rename(out/"result.jsonl")
    (out/"summary.json").write_text(dump(summary),encoding="utf8")
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("inputs",type=Path,nargs="+")
    parser.add_argument("--limit",type=int)
    args=parser.parse_args()
    cv2.setNumThreads(1)
    print(dump(generate(args.out,args.inputs,args.limit)))
