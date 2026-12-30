"""Zero-copy TSR background candidates. Never use a frame-wide decision as a box mask."""
import json,hashlib,re,time,math,os
from pathlib import Path
from collections import defaultdict

SCOPE="tsr-other-and-back-v1"

def eligible(hit,excluded):
    group=hit.get("face_group","front")
    if group not in ("front","back") or hit.get("human_answer") in ("reject","unsure"):return None
    if group=="back":return "back"
    if excluded or hit.get("simulation_only"):return None
    code=hit.get("manual_label") or hit.get("fine_code") or hit.get("label")
    return "other" if str(code).lower()=="other" else None

def valid(box,width,height):
    if not isinstance(box,list) or len(box)!=4 or not all(isinstance(n,(int,float)) and math.isfinite(n) for n in box):return False
    x,y,r,b=box
    return 0<=x<r<=width and 0<=y<b<=height

def frames(rows,selected,excluded):
    result=defaultdict(dict)
    protected=defaultdict(list)
    for row in rows:
        sha=row["sha256"]
        if selected and sha not in selected:continue
        w,h=row["width"],row["height"]
        for i,hit in enumerate(row["hits"]):
            kind=eligible(hit,sha in excluded)
            if not kind:
                if valid(hit.get("box"),w,h):protected[sha].append(hit["box"])
                continue
            if not valid(hit.get("box"),w,h):raise ValueError("标牌框越界，请重新复核")
            cc=hit.get("country") or row.get("country")
            if not re.fullmatch("[A-Z]{2}",str(cc or "")):
                cc=next((s for s in reversed(Path(row["path"]).parts) if re.fullmatch("[A-Z]{2}",s)),None)
            if not cc:raise ValueError("标牌国家未记录，无法建立同国家仿真池")
            frame=result[cc].setdefault(sha,dict(path=row["path"],sha256=sha,width=w,height=h,boxes=[]))
            frame["boxes"].append(dict(box=hit["box"],source_index=hit.get("source_index",i),
                kind=kind,score=hit.get("score"),simulation_only=True))
    for entries in result.values():
        for sha,entry in entries.items():entry["protected_boxes"]=protected[sha]
    return {cc:list(entries.values()) for cc,entries in result.items()}

def export(folder,state,body,pool_dir):
    from fine35 import attach,BACK
    cfg=state["config"]
    if not (cfg.get("tsr_route") or cfg.get("policy")=="sk-tsr-v3"):raise ValueError("仅支持交通标牌任务")
    if state.get("state") not in ("review","ready","delivered"):raise ValueError("请在扫描完成后转入仿真池")
    keys=body.get("selected") or []
    if not isinstance(keys,list) or any(not isinstance(k,str) or not re.fullmatch("[0-9a-f]{64}",k) for k in keys):
        raise ValueError("无效的候选选择")
    if not keys and body.get("scope")!="all_eligible":raise ValueError("请选择标牌帧或确认全部可用标牌")
    rows=json.loads((folder/"rows.json").read_bytes())
    excluded=json.loads((folder/"excluded.json").read_bytes()) if (folder/"excluded.json").exists() else []
    if cfg.get("tsr_route"):
        attach(folder,state,rows)
        if not state.get("fine35"):raise ValueError("细分类尚未就绪，请稍后重试")
        if (folder/"face-review.json").exists():
            backs=json.loads((folder/"rows.json").read_bytes())
            attach(folder,dict(state),backs,BACK)
            rows.extend(backs)
    by_country=frames(rows,set(keys),set(excluded))
    if not by_country:raise ValueError("没有可用的 Other 或背面标牌框")
    pool_dir=Path(pool_dir)
    if pool_dir.resolve()!=pool_dir or not pool_dir.is_dir():raise ValueError("仿真池目录无效")
    created=[]
    for cc,items in sorted(by_country.items()):
        signature=hashlib.sha256(json.dumps(items,sort_keys=True,allow_nan=False).encode()).hexdigest()
        pid="CLEAN_TSR_SIM_"+cc+"_"+folder.name+"_"+signature[:16]
        dest=pool_dir/(pid+".json")
        count=sum(len(x["boxes"]) for x in items)
        payload=dict(pool_id=pid,name="TSR 仿真底图 · "+cc+" · "+folder.name[:8],source_job=folder.name,
            module="TSR",country=cc,state="done",scope=SCOPE,zero_copy=True,training_eligible=False,
            created_at=time.time(),frame_count=len(items),box_count=count,frames=items)
        if dest.is_symlink():raise ValueError("仿真池路径异常")
        if dest.exists():
            old=json.loads(dest.read_bytes())
            if any(old.get(k)!=v for k,v in payload.items() if k!="created_at"):raise ValueError("仿真池快照不一致")
        else:
            import tempfile
            with tempfile.NamedTemporaryFile(dir=pool_dir,delete=False) as f:
                f.write(json.dumps(payload,ensure_ascii=False,allow_nan=False).encode())
            os.replace(f.name,dest)
        created.append(dict(pool_id=pid,country=cc,count=len(items),boxes=count))
    return dict(pool_id=" · ".join(x["pool_id"] for x in created),count=sum(x["count"] for x in created),
                boxes=sum(x["boxes"] for x in created),pools=created)

def allowed_slots(manifest):
    if not manifest:return None
    data=json.loads(Path(manifest).read_bytes())
    if not str(data.get("pool_id","")).startswith("CLEAN_TSR_SIM_") and data.get("scope")!=SCOPE:return None
    if data.get("scope")!=SCOPE or not data.get("frames"):raise ValueError("缺少仿真框清单")
    return {r["path"]:r for r in data["frames"]}

def filter_targets(slots,path,dets):
    if slots is None:return dets
    import source_frames
    entry=slots.get(str(path))
    if not entry or hashlib.sha256(source_frames.read_bytes(path)).hexdigest()!=entry["sha256"]:
        raise ValueError("仿真底图与快照不一致")
    def match(b):
        x,y,r,t=b
        for item in entry["boxes"]:
            if item.get("kind") not in ("other","back") or not item.get("simulation_only"):continue
            a,c,u,v=item["box"]
            inter=max(0,min(r,u)-max(x,a))*max(0,min(t,v)-max(y,c))
            if inter>0 and inter>=.65*((r-x)*(t-y)+(u-a)*(v-c)-inter):return True
        return False
    def safe(b):
        x,y,r,t=b
        return not any(min(r,u)>max(x,a) and min(t,v)>max(y,c) for a,c,u,v in entry["protected_boxes"])
    return [(d,s) for d,s in dets if match(d["bbox"]) and safe(d["bbox"])]
