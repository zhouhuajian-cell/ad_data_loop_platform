"""Release a P1 prelabel bundle only after ledger, content, quota and ancestry checks."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import os
import json
import csv
import sys
import hashlib
import zipfile
import cv2
import numpy as np
import base64
from tsr_p1_batch import ROOT,ID,read,atomic,digest,PLATFORM
from tsr_p0_package import build_package, readback
from tsr_p0_report import write_html
from tsr_p1_reconcile import combined, check, delivery
from tsr_p1_compare import compare
from tsr_p1_country import evaluate
from tsr_p1_returns import run as returns
from tsr_p1_sources import load_sources

LABELS=dict(catalog_quarantine="素材内容待核",symbol_mismatch="图案与标签不符",uncertain_symbol="图案证据不足",outside_current_catalog="不在本轮白名单",face_geometry_unverified="几何未确认",unknown="未知",no_geometry="未获轮廓证据",
            reserved="盲审保留",unconfirmed_source="外缘未获独立确认",material_cap="素材配额已满",
            track_duplicate="同轨迹择优去重",similar_content="原牌内容过于相似",weak_texture="图案对比度低",
            weak_change="变化较弱",weak_artwork="素材结构风险",defect_hint="缺陷提示",pixel_check_failed="像素未过",
            neighbor_or_empty="邻牌保护或无有效变化",neighbor_overlap="邻牌重叠",semantic_conflict="类别冲突",
            independent_unmatched="原质检未定位",rc10m_unmatched="RC10M 未匹配",residual_bright_rim="残余亮边",
            refined_bbox_undercoverage="覆盖不足",refined_bbox_overgrowth="外框过大",triangle_orientation_mismatch="三角方向不符",
            triangle_orientation_unverified="三角方向不明",low_contrast="对比度不足",geometry_area="面积不符",
            source_geometry="原框几何不符",raw_overlap="原框重叠不足",perspective_unstable="透视不稳",
            face_or_front_unverified="朝向未确认",structure_mismatch="结构不符",severe_deformation="疑似变形",
            outline_coverage="轮廓覆盖不足",broken_band="文字或色带断裂",asset_aspect="素材比例不符",
            source_circle_aspect_ambiguous="原牌比例不符",insufficient_change="修改量不足",no_asset="无可用素材",
            selected="入选",passed="已通过",ok="已通过",shape="形状待判",aspect="长宽比过滤",small="目标偏小",
            clipped="边界裁断",bright_halo="光晕",texture_loss="纹理丢失",almost_unchanged="几乎未改变")
NAMES={"square":"方形","triangle":"三角形","circle":"圆形"}
GEO="face_geometry_unverified"


def jpeg(p,sha):
    raw=Path(p).read_bytes()
    check(digest(raw)==sha,"sample hash")
    return cv2.imdecode(np.frombuffer(raw,np.uint8),1)


def crop(frame,bb):
    x,y,r,b=bb
    width=max(94,round(3.0*max(r-x,b-y)))
    height=round(width*9/16)
    a=max(0,min((x+r-width)//2,frame.shape[1]-width))
    c=max(0,min((y+b-height)//2,frame.shape[0]-height))
    cut=cv2.resize(frame[c:c+height,a:a+width],(480,270),interpolation=cv2.INTER_CUBIC)
    ok,out=cv2.imencode(".jpg",cut,[cv2.IMWRITE_JPEG_QUALITY,93])
    check(ok,"sample")
    return "data:image/jpeg;base64,"+base64.b64encode(out).decode()


def original_ids(r):
    return {t["target_id"] for t in r["frame"]["targets"] if t["usable"]}


def attribution(data,fid):
    if fid not in data["old"]:
        return "扩展初筛"
    old=data["old"][fid]
    if old["reason"]==GEO:
        edited={o["target_id"] for o in data["winners"][fid]["objects"]}
        return "几何 · 原目标" if original_ids(old)&edited else "几何 · 同帧其他牌"
    if old["status"]=="passed":
        return "P0 保留"
    return "其他失败找回"


def samples(data):
    seen=Counter()
    chosen=[]
    for fid in sorted(data["ids"],key=lambda f:digest(("gallery"+f).encode())):
        r=data["winners"][fid]
        obj=r["objects"][0]
        group=attribution(data,fid)
        key=group,obj["shape"]
        if seen[key]>=3 or seen[obj["material"]]>=2:
            continue
        seen[key]+=1
        seen[obj["material"]]+=1
        bb=obj["bbox"]
        before=crop(jpeg(r["frame"]["path"],fid),bb)
        after=crop(jpeg(r["image"],r["image_sha256"]),bb)
        chosen.append(dict(id=fid[:10],group=group,before=before,after=after,
                           note="%s · %s · 回检 %.3f"%(NAMES[obj["shape"]],obj["material"],obj["rc10m_check"]["confidence"])))
    return sorted(chosen,key=lambda s:(s["group"]!="几何 · 原目标",s["group"],s["id"]))


def calibration(data,version):
    rows=[]
    for fid in data["ids"]:
        o=data["winners"][fid]["objects"][0]
        tr=data["tracks"][o["target_id"]]
        rows.append(dict(country="RO",version=version,id=fid,digest=fid,group=tr["track_id"],
                         split="pool",stratum=o["shape"],score=o["rc10m_check"]["confidence"],
                         quality=(tr["quality"]-int(tr["quality"]>=1))/.99))
    source=ROOT/"withdrawn.json"
    report=evaluate(dict(country="RO",version=version,existing=True,
                        withdrawn=read(source) if source.exists() else [],rows=rows,seed="p1",per_stratum=3))
    check(not report["auto_release"] and report["status"]!="withdrawn","invalid or withdrawn policy")
    return report


def chosen_records(data):
    for fid in data["ids"]:
        r=data["rows"][fid]
        record=r["record"]
        check(record==data["winners"][fid],"winner mismatch")
        provenance={}
        for obj in record["objects"]:
            tid=obj["target_id"]
            provenance[tid]=data["tracks"][tid]
        extra={"symbol_check":data["recognition"][fid]} if "recognition" in data else {}
        yield dict(record,batch_id=r["batch_id"],**extra,origin=attribution(data,fid),track_evidence=provenance,
                   input_screen=data["checks"][fid],stage=r["attempts"][-1]["mode"],
                   source_confirmation=r["attempts"][-1].get("source_confirmation"),
                   measured_source=r["attempts"][-1].get("measured_source"))


def assemble(data,output):
    chosen=set(data["ids"])
    old=data["old"]
    geo={k for k,v in old.items() if v["reason"]==GEO}
    previous={k for k,v in old.items() if v["status"]=="passed"}
    reserved=set(read("suppress-samples.json"))
    check(not chosen&reserved,"reserved image in delivery")
    checked=set(data["rows"])
    passed=set(data["winners"])
    check(chosen<=passed<=checked,"coverage")
    allsets=(data["main"],data["extra"],data["balanced"],data.get("symbol_retry",{}),data.get("catalog_retry",{}))
    def attempts(fid):
        return [a for rows in allsets for a in rows.get(fid,{}).get("attempts",[])]
    rendered={fid for fid in checked if any(a["rendered"] for a in attempts(fid))}
    check(passed<=rendered,"render drift")
    def outcome(fid):
        if fid in chosen:
            return "selected"
        if fid in reserved:
            return "reserved"
        if fid in data["decisions"]:
            return data["decisions"][fid]
        if fid not in checked:
            return "no_geometry"
        r=data["extra"].get(fid,data["rows"][fid])
        return r["reason"]
    reasons=Counter(outcome(fid) for fid in checked-chosen)
    greasons=Counter(outcome(fid) for fid in geo-chosen)
    attribution_counts=Counter(attribution(data,f) for f in chosen)
    shapes=Counter(o["shape"] for f in chosen for o in data["winners"][f]["objects"])
    first_fail=sum(1 for fid in chosen if not attempts(fid)[0]["passed"] or
                   (fid in data["balanced"] and data["balanced"][fid]["chosen"]) or fid in data.get("symbol_retry",{}) or fid in data.get("catalog_retry",{}))
    stats=data["report"]
    route=Counter(a["route"] for f in checked for a in attempts(f))
    check(sum(route.values())==stats["attempts"],"attempt total")
    manifest_dir=output/"packages"
    recs=list(chosen_records(data))
    binding=digest(json.dumps(recs,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
    receipt=output/"receipt.json"
    if receipt.exists():
        sealed=read(receipt)
        check(sealed["binding"]==binding,"sealed delivery changed")
        package=manifest_dir/sealed["package_name"]
    else:
        try:
            package=build_package(recs,manifest_dir,mode="prelabel")
        except FileExistsError as exc:
            package=Path(str(exc))
            check(package.parent==manifest_dir,"destination")
    report=delivery(package,data["winners"],data["selection"],chosen,old)
    m=readback(package)
    check(m["training_eligible"] is False and len(chosen)==m["frame_count"]==report["frames"],"wrong eligibility")
    check(m["object_count"]==report["tracks"]==sum(shapes.values()),"edit count")
    for rec in recs:
        frame=rec["frame"]
        check(rec==read(package/(frame["frame_id"]+".json"))["record"],"trace drift")
    verified=dict(job_id=ID,package_name=package.name,binding=binding,mode="prelabel")
    atomic(receipt,verified)
    # Primary and recovery queues are never rewritten. Compare only the validated overlay.
    diff=compare(ROOT,package,additions=data["additions"],rescue_attempts=data["extra"])
    check(diff["package"]["total"]["frames"]==len(chosen) and diff["package"]["total"]["repeated_tracks"]==0,
          "comparison mismatch")
    check(diff["sources"][GEO]["selected"]==len(geo&checked),"geometry coverage")
    atomic(output/"comparison.json",diff)
    cal=calibration(data,package.name)
    atomic(output/"calibration.json",cal)
    truth=output/"truth"
    if not truth.exists():
        # Derive source bindings independently of the generated annotations.
        sources=read("source-bindings.json")
        gaps=returns([package],truth,sources)
    else:
        gaps=read(truth/"summary.json")
    check(gaps["frames"]==len(chosen) and gaps["verified"]==0 and gaps["tasks"]==len(chosen),"truth binding")
    summary=dict(job_id=ID,country="RO",source_job=read(ROOT/"job.json")["source_job"],state="已回读 · 预标注",
          counts=dict(valid=20942,detected=8187,boxes=19456,candidates=len(checked),done=len(checked),
                      rendered=len(rendered),qc_passed=len(passed),delivered=len(chosen),attempts=sum(route.values()),
                      recovered=first_fail,failed=len(checked-passed)),
          delivery=dict(mode="预标注",training_eligible=False,readback=True,package_name=package.name,
                        blockers=["只含替换目标，尚无同帧完整真值与独立语义确认。未用于训练。"]),
          screening=stats.get("symbol"),catalog=stats.get("catalog"),comparison=dict(baseline=len(previous),target=500,retained=len(chosen&previous),added=len(chosen-previous),
                    lost=len(previous-chosen),distinct_tracks=report["tracks"],duplicate_frames=reasons["track_duplicate"]),
          geometry=dict(total=len(geo),proposed=len(geo&checked),rendered=len(geo&rendered),passed=len(geo&passed),
                    selected=len(geo&chosen),same=attribution_counts["几何 · 原目标"],other=attribution_counts["几何 · 同帧其他牌"],
                    reasons={LABELS.get(k,k):n for k,n in greasons.items()}),
          shapes={NAMES[k]:n for k,n in shapes.items()},materials=stats["assets"],
          reasons={LABELS.get(k,k):n for k,n in reasons.items()},sources=attribution_counts,
          samples=samples(data))
    check(sum(greasons.values())+len(chosen&geo)==1120 and
          len(chosen&geo)==summary["geometry"]["same"]+summary["geometry"]["other"],"geometry breakdown")
    atomic(output/"summary.json",summary)
    write_html(summary,Path("code/index.html"),output/"report.html")
    audit=dict(ok=True,**stats,package=report,receipt=verified,counts=summary["counts"],geometry=summary["geometry"],
               routes=route,truth=gaps,calibration=cal["status"],release=summary["comparison"],sources=attribution_counts)
    atomic(output/"audit.json",audit)
    atomic(output/"selection.json",data["ids"])
    # Store frame-level reasons even for P0 inputs for which no secondary outline was available.
    header=["原图SHA256","P0结果","P1结果","原目标或同帧来源","尝试次数","轨迹ID","素材","输出标注","来源批次"]
    records=[]
    issues=[]
    for fid in sorted(checked|geo):
        result=data["rows"].get(fid,{})
        if fid not in chosen:
            result=data.get("catalog_retry",{}).get(fid,data.get("symbol_retry",{}).get(fid,data["extra"].get(fid,result)))
        prior=old.get(fid,{}).get("reason",data["selection"].get(fid,{}).get("stage","unknown"))
        objs=data["winners"][fid]["objects"] if fid in chosen else []
        track="|".join(data["tracks"][o["target_id"]]["track_id"] for o in objs)
        note=outcome(fid)
        row=[fid,LABELS.get(prior,prior),LABELS.get(note,note),attribution(data,fid) if objs else "",
             len(attempts(fid)),track,"|".join(o["material"] for o in objs),
             fid+".json" if objs else "",result.get("batch_id","")]
        records.append(row)
        if fid not in chosen and result.get("route") in ("exception","candidate"):
            issues.append(row)
    for name,table in (("frames",records),("exceptions",issues)):
        with (output/(name+".csv")).open("w",encoding="utf-8-sig",newline="") as stream:
            w=csv.writer(stream)
            w.writerow(header)
            w.writerows(table)
    print(json.dumps({k:v for k,v in summary.items() if k not in ("materials","samples")},ensure_ascii=False),flush=True)
    print("review flags",len(issues),"manifest",package.name)
    return package


if __name__=="__main__":
    os.umask(0o077)
    output=ROOT/"release"
    output.mkdir(exist_ok=True)
    data=combined()
    assemble(data,output)
