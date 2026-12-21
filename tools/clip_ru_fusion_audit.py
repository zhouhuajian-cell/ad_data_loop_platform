"""Read-only RU fusion release audit, with representative source/overlay sheets."""
import argparse
import collections
import json
import math
import random
import zlib
from pathlib import Path

import clip_flow as flow
from clip_evidence import DIMENSIONS

VERSION="ten-v3-context-sensor-fusion"


def unpack(blob):
    return json.loads(zlib.decompress(blob)) if blob else {}


def inspect(project,output):
    from PIL import Image, ImageDraw, ImageFont
    rng=random.Random(20261221)
    output.mkdir(parents=True,exist_ok=True)
    coverage=collections.Counter()
    pending=collections.Counter()
    errors=[]
    samples=[]
    fusion=collections.Counter()
    by_time=collections.defaultdict(list)
    by_risk=collections.defaultdict(list)
    with flow.db() as c:
        rows=list(c.execute("""SELECT c.id,c.name,c.n,c.src_hash,q.state,q.context_state,q.error,
            r.version,r.completed,r.new_revision,e.source_hash,e.policy,e.confirmed,e.pending,c.tags,e.updated
            FROM clips c LEFT JOIN evidence_queue q USING(id)
            LEFT JOIN clip_refresh r USING(id) LEFT JOIN evidence_records e USING(id)
            WHERE c.active=1 AND c.project=? ORDER BY c.id""",(project,)))
        for row in rows:
            uid=row["id"]
            if (row["state"],row["context_state"],row["version"])!=("done","done",VERSION) or not row["completed"] or row["source_hash"]!=row["src_hash"]:
                errors.append(dict(id=uid,issue="incomplete_or_stale",state=row["state"],context=row["context_state"]))
                continue
            record=c.execute("select * from evidence_records where id=?",(uid,)).fetchone()
            stored=unpack(record["evidence"]);summary=stored["summary"];ctx=unpack(record["context"])
            confirmed=json.loads(row["confirmed"]);candidate=json.loads(row["pending"])
            if row["new_revision"]!=flow.evidence_revision(record):
                errors.append(dict(id=uid,issue="revision_mismatch"))
            def canonical(values):
                return {dim:{flow.canonical_label(v) for v in values.get(dim,[])} for dim in DIMENSIONS}
            expected=canonical(confirmed)
            if canonical(json.loads(row["tags"]))!=expected:
                errors.append(dict(id=uid,issue="published_tag_mismatch"))
            for table in ("facet","verified_facet"):
                actual={dim:set() for dim in DIMENSIONS}
                for item in c.execute("select dim,val from "+table+" where id=?",(uid,)):
                    if item["dim"] in actual:actual[item["dim"]].add(flow.canonical_label(item["val"]))
                if actual!=expected:errors.append(dict(id=uid,issue=table+"_mismatch"))
            finalized=c.execute("select tags from clip_final_tags where id=?",(uid,)).fetchone()
            if not finalized or canonical({k:v.get("verified",[]) for k,v in json.loads(finalized[0]).items()})!=expected:
                errors.append(dict(id=uid,issue="final_tag_mismatch"))
            quality=c.execute("select count(*) from clip_quality where id=? and src=? and updated=?",(uid,row["src_hash"],row["updated"])).fetchone()[0]
            if quality!=len(DIMENSIONS):errors.append(dict(id=uid,issue="quality_record_mismatch",count=quality))

            if summary.get("fusion_policy")!="clip-target-fusion-v1" or ctx.get("context_fusion_policy")!="clip-context-sensor-fusion-v9" or ctx.get("adjudication_policy")!="clip-evidence-adjudication-v1":
                errors.append(dict(id=uid,issue="wrong_fusion_policy"))
            if row["policy"]!="clip-evidence-v2" or len(stored["detection"]["frames"])!=row["n"]:
                errors.append(dict(id=uid,issue="frame_count_or_contract"))
            if summary.get("sensor_fusion_error") or ctx.get("lidar_events",{}).get("state")=="error":
                errors.append(dict(id=uid,issue="sensor_error",detail=summary.get("sensor_fusion_error") or ctx.get("lidar_events",{}).get("error")))
            fs=summary.get("static_obstacle_observations",{}).get("diagnostics",{})
            if fs.get("sampled_frames")!=row["n"]:errors.append(dict(id=uid,issue="static_frame_coverage"))
            for dim in DIMENSIONS:
                values=confirmed.get(dim,[])
                coverage[dim]+=bool(values)
                pending[dim]+=bool(candidate.get(dim))
                if not values:by_risk[dim+"_unknown"].append(uid)
                if values and any(value.startswith("无") for value in values) and len(values)>1:
                    errors.append(dict(id=uid,issue="positive_negative_conflict",dimension=dim,values=values))
            by_time[(confirmed.get("time") or ["未知"])[0]].append(uid)
            for label in confirmed.get("events",[]):
                if label!="无事件":by_risk["event_"+label].append(uid)
            if confirmed.get("traffic_sign")==["无交通标志"]:by_risk["negative_sign"].append(uid)
            if confirmed.get("static_obstacles")==["无障碍物"]:by_risk["negative_static"].append(uid)
            for ts in summary.get("proof",{}).get("objects",{}).values():
                for track in ts:
                    if track.get("source")!="lidar_camera":continue
                    fusion["camera_lidar_matches"]+=len(track["frames"])
                    fusion["projection_iou_sum"]+=sum(track.get("projection_iou",[]))
                    fusion["projection_iou_count"]+=len(track.get("projection_iou",[]))
                    for points in track.get("raw_points",[]):
                        if points is not None:
                            fusion["raw_point_corrections"]+=1
                            if points<3:errors.append(dict(id=uid,issue="unsupported_raw_correction"))
            fusion["semantic_contours"]+=len(ctx.get("geometry",{}).get("static_boxes",[]))
            fusion["source_valid"]+=1
    # Validate the same source-aligned boxes used by the production browser.
    for row in rows:
        if (row["state"],row["context_state"])!=("done","done"):continue
        uid=row["id"]
        result=flow.frame_boxes(uid)
        if len(result.get("frames",{}))!=row["n"]:
            errors.append(dict(id=uid,issue="box_frame_alignment",expected=row["n"],actual=len(result.get("frames",{}))))
        for idx,entry in result.get("frames",{}).items():
            width,height=entry.get("width"),entry.get("height")
            if entry.get("boxes") and (not width or not height or int(idx)<0 or int(idx)>=row["n"]):
                errors.append(dict(id=uid,issue="invalid_box_frame",frame=idx));continue
            for box in entry.get("boxes",[]):
                v=box.get("box",[])
                fusion["display_boxes"]+=1
                fusion["box_source_"+str(box.get("source") or "unknown")]+=1
                if len(v)!=4 or not all(math.isfinite(x) for x in v) or not (0<=v[0]<v[2]<=width+.1 and 0<=v[1]<v[3]<=height+.1):
                    errors.append(dict(id=uid,issue="invalid_box_geometry",frame=idx,box=v))
                if any(not (0<=x<=width+.1 and 0<=y<=height+.1) for x,y in box.get("polygon",[])):
                    errors.append(dict(id=uid,issue="invalid_polygon",frame=idx))
    # Deterministic stratified audit: random day/night, then independently sampled risks.
    chosen={}
    for label,n in (("白天",6),("夜晚",6),("未知",2)):
        for uid in rng.sample(by_time[label],min(n,len(by_time[label]))):
            chosen.setdefault(uid,[]).append(label)
    for risk in ("road_shape_unknown","junction_unknown","road_surface_unknown","events_unknown","negative_sign","negative_static","event_车辆超车","event_排队等待","event_拥堵缓行"):
        if by_risk[risk]:
            uid=rng.choice(by_risk[risk]);chosen.setdefault(uid,[]).append(risk)
    palette={"objects":"#35baff","traffic_sign":"#ffbb36","static":"#2cf08c","candidate":"#c37dff"}
    try:font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",13)
    except OSError:font=ImageFont.load_default()
    with flow.db() as c:
        for i,(uid,reasons) in enumerate(chosen.items()):
            row=c.execute("""select c.name,e.evidence,e.confirmed,e.pending,e.context from clips c
                join evidence_records e using(id) where c.id=?""",(uid,)).fetchone()
            source=flow.source(c,uid);stored=unpack(row["evidence"]);ctx=unpack(row["context"])
            indices=sorted({0,len(source["frame_paths"])//2,len(source["frame_paths"])-1})
            boxes=flow.frame_boxes(uid)["frames"]
            sheet=Image.new("RGB",(1280,360*len(indices)),(8,10,16));draw=ImageDraw.Draw(sheet)
            selected=[]
            for j,frame_index in enumerate(indices):
                from source_frames import image
                with image(source["frame_paths"][frame_index]) as im:
                    pic=im.convert("RGB").resize((640,360))
                sheet.paste(pic,(0,360*j));sheet.paste(pic,(640,360*j))
                draw.text((5,360*j+5),f"{i:02d} {uid[:8]} frame {frame_index}",font=font,fill="white")
                f=boxes.get(str(frame_index),{});records=[]
                for bi,b in enumerate(f.get("boxes",[])):
                    w,h=f["width"],f["height"]
                    v=[round(x*(640/w if k%2==0 else 360/h),1) for k,x in enumerate(b["box"])]
                    xy=[v[k]+(640 if k%2==0 else 360*j) for k in range(4)]
                    src=b.get("source","")
                    if src=="xml_annotation":continue
                    color=palette["candidate"] if src=="vision_candidate" else palette["static"] if src in ("semantic_mask","static") else palette["objects"]
                    if "标志" in b["label"] or b["label"] in ("红绿灯","限速","人行横道类"):color=palette["traffic_sign"]
                    if b.get("polygon"):
                        points=[(640+x*640/w,360*j+y*360/h) for x,y in b["polygon"]]
                        draw.line(points+[points[0]],fill=color,width=2)
                    else:draw.rectangle(xy,outline=color,width=2)
                    draw.text((xy[0],max(360*j,xy[1]-14)),str(bi),font=font,fill=color)
                    records.append(dict(index=bi,label=b["label"],source=src,box=v,confidence=b.get("confidence")))
                selected.append(dict(frame=frame_index,boxes=records))
            sheet.save(output/f"sample-{i:02d}-{uid[:8]}.jpg",quality=91)
            samples.append(dict(index=i,id=uid,name=row["name"],strata=reasons,confirmed=json.loads(row["confirmed"]),pending=json.loads(row["pending"]),
                metadata=ctx.get("lidar_events",{}).get("metadata_raw",{}),frames=selected))
    if fusion["projection_iou_count"]:
        fusion["projection_iou_mean"]=round(fusion["projection_iou_sum"]/fusion["projection_iou_count"],4)
    report=dict(project=project,total=len(rows),coverage=dict(coverage),pending=dict(pending),fusion=dict(fusion),errors=errors,samples=samples)
    (output/"audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(json.dumps({k:v for k,v in report.items() if k!="samples"},ensure_ascii=False))
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--project",default="RU_compensate_2026")
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    inspect(args.project,args.output)
