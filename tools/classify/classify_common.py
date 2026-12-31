"""Shared, model-independent classification contract and deterministic selection."""
import hashlib
import json
import math
import os
from pathlib import Path
from collections import Counter
import tempfile

VERSION="classification-v1"
UNMATCHED="未命中"
FALLBACKS={UNMATCHED,"其他"}
PRESETS={
    "道路类型":["城市道路","非城市道路","高速"],
    "天气":["晴天","阴天","雨天","雪天","雾天"],
    "光照":["白天","夜晚","黄昏","逆光"],
    "道路结构":["路口","环岛","隧道","桥梁","普通道路"],
    "交通密度":["畅通","缓行","拥堵"],
    "特殊场景":["施工","事故","临时管制","其他"]
}
GLOSS=dict(zip(
    "城市道路 非城市道路 高速 晴天 阴天 雨天 雪天 雾天 白天 夜晚 黄昏 逆光 路口 环岛 隧道 桥梁 普通道路 畅通 缓行 拥堵 施工 事故 临时管制 其他".split(),
    ["built-up urban streets with sidewalks, shops and buildings",
     "an ordinary undivided rural or country road outside town through fields or woodland",
     "a divided controlled-access motorway with barriers, express lanes or freeway exit signs",
     "clear sunny weather","overcast clouds without rain","rainy weather with wet pavement and raindrops","snowfall or snowy ground","fog and poor visibility",
     "daylight","nighttime in the dark","sunset or twilight","driving into strong glare from the sun",
     "a street junction with intersecting roads","a roundabout with a central island","driving inside a tunnel","driving on a bridge over a river or road","a regular uninterrupted street",
     "light traffic on a free-flowing road","moderate slow moving traffic","a dense traffic jam with queuing cars",
     "roadworks with construction equipment","a traffic collision or crashed vehicle","temporary traffic control with barriers and cones","ordinary traffic without an unusual event"]))
GLOSS["高速道路"]=GLOSS["高速"]
GLOSS["高速公路"]=GLOSS["高速"]
GLOSS["乡村道路"]="a local road in the countryside"


TARGET_ALIASES={
    "高速公路":"高速","高速道路":"高速","城市":"城市道路","市区":"城市道路","市区道路":"城市道路",
    "乡村":"非城市道路","乡村道路":"非城市道路","郊外":"非城市道路","下雨":"雨天","夜间":"夜晚","黑夜":"夜晚","堵车":"拥堵",
}


def sibling_negatives(target):
    """Return (sibling_classes, is_exhaustive_partition) for a target class."""
    canon=TARGET_ALIASES.get(target,target)
    for items in PRESETS.values():
        if canon in items:
            sibs=[x for x in items if x!=canon and x!=target and x not in FALLBACKS]
            exhaustive="其他" not in items
            return sibs,exhaustive
    return [],False


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def put(file,obj):
    with tempfile.NamedTemporaryFile(dir=file.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode())
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,file)


def load(file,default=None):
    return json.loads(file.read_bytes()) if file.is_file() else default


def text(s,limit):
    if not isinstance(s,str) or not s.strip() or len(s)>limit or not s.isprintable() or any(c in s for c in "<>"):
        raise ValueError("名称不能为空、过长或包含特殊控制字符")
    return s.strip()


def config(body):
    raw_labels=body.get("labels")
    if not isinstance(raw_labels,list) or not 1<=len(raw_labels)<=24:
        raise ValueError("请填写 1 到 24 个分类")
    raw_labels=[text(v,40) for v in raw_labels]
    if len({v.casefold() for v in raw_labels})!=len(raw_labels):
        raise ValueError("类别名称不能重复")

    single_target=bool(body.get("single_target")) or len(raw_labels)==1
    if single_target:
        biz=[x for x in raw_labels if x!=UNMATCHED]
        if len(biz)!=1 or biz[0] in FALLBACKS:
            raise ValueError("单类挖掘请指定 1 个具体目标类别（不能为‘其他’或‘未命中’）")
        target_name=biz[0]
        labels=[target_name,UNMATCHED]
        multi=False
    else:
        if UNMATCHED in raw_labels:
            raise ValueError("多类模式请使用‘其他’作为兜底类别")
        labels=raw_labels
        multi=body.get("multi",False)
        if type(multi)!=bool:
            raise ValueError("分类策略无效")

    scheme=text(body.get("scheme") or (labels[0] if single_target else ""),100)
    strategy=body.get("strategy","all")
    if strategy not in ("all","balanced","quota"):
        raise ValueError("分类策略无效")
    if single_target and strategy=="balanced":
        raise ValueError("单类挖掘请选择‘全量命中’或‘指定目标数量’")

    exclude_other=bool(body.get("exclude_other",False)) and ("其他" in labels) and len(labels)>2
    raw_targets=body.get("targets",{})
    clean_targets={}
    if strategy=="quota":
        if not isinstance(raw_targets,dict):
            raise ValueError("请逐类填写正整数目标数")
        if single_target:
            n=raw_targets.get(labels[0])
            if type(n)!=int or not 1<=n<=1000000:
                raise ValueError("请填写 1 到 100 万的目标张数")
            clean_targets={labels[0]:n,UNMATCHED:0}
        else:
            allowed=set(labels)
            if not set(raw_targets)<=allowed:
                raise ValueError("目标配额包含未知类别")
            for k in labels:
                if k=="其他" and exclude_other and k not in raw_targets:
                    clean_targets[k]=0
                    continue
                n=raw_targets.get(k)
                if k=="其他" and exclude_other and n==0:
                    clean_targets[k]=0
                    continue
                if type(n)!=int or not 1<=n<=1000000:
                    raise ValueError("请逐类填写正整数目标数")
                clean_targets[k]=n
            if not any(v>0 for v in clean_targets.values()):
                raise ValueError("至少需要一个正整数目标配额")

    spec=body.get("interval")
    if not isinstance(spec,dict) or spec.get("unit") not in ("frame","s","min","h") or type(spec.get("value"))!=int or not 1<=spec["value"]<=9007199254740991:
        raise ValueError("请填写正整数抽帧间隔")

    multi_spec=dict(scheme=scheme,labels=labels,multi=multi)
    if single_target:
        multi_spec["single_target"]=True
    default_title=("单类挖掘 · "+labels[0]) if single_target else ("分类挖掘 · "+scheme)
    raw_group=body.get("group")
    group=raw_group.strip()[:64] if isinstance(raw_group,str) and raw_group.strip().isprintable() else ""
    raw_gname=body.get("group_name")
    group_name=text(raw_gname,80) if isinstance(raw_gname,str) and raw_gname.strip() else "分类挖掘"
    out=dict(multi_spec,policy=VERSION,task_name=text(body.get("name") or default_title,120),
             single_target=single_target,exclude_other=exclude_other,
             strategy=strategy,targets=clean_targets if strategy=="quota" else {},
             review7b=body.get("review7b",True) is True,feedback=body.get("feedback",True) is True,
             scheme_id=digest([VERSION,multi_spec]),interval=spec,stride=spec["value"] if spec["unit"]=="frame" else 1,
             per_second=False,limit=0,goals={},target="",mode="object",project="",group=group,group_name=group_name,
             reuse_tags=False,expand=False,incremental=False,confidence=None)
    return out


def active_business_labels(cfg):
    labels=cfg["labels"]
    if cfg.get("single_target"):
        return [labels[0]]
    if cfg.get("exclude_other"):
        biz=[k for k in labels if k not in FALLBACKS]
        if biz:
            return biz
    return labels


def selected(rows,cfg):
    names=cfg["labels"]
    pools={name:[] for name in names}
    for i,r in enumerate(rows):
        for name in r["classes"]:
            if name in pools:
                pools[name].append(i)
    if cfg.get("single_target"):
        target=names[0]
        indices=pools[target]
        if cfg["strategy"]=="all":
            return {i:[target] for i in indices}
        take=min(cfg["targets"].get(target,0),len(indices))
        chosen={}
        for j in range(take):
            idx=indices[((2*j+1)*len(indices))//(2*take)]
            chosen[idx]=[target]
        return chosen
    if cfg["strategy"]=="all":
        if cfg.get("exclude_other"):
            biz=set(active_business_labels(cfg))
            return {i:[c for c in r["classes"] if c in biz] for i,r in enumerate(rows)
                    if any(c in biz for c in r["classes"])}
        return {i:r["classes"] for i,r in enumerate(rows)}
    biz_names=active_business_labels(cfg)
    cap=min(len(pools[k]) for k in biz_names) if cfg["strategy"]=="balanced" else 0
    chosen={}
    iter_names=biz_names if cfg["strategy"]=="balanced" else names
    for label in iter_names:
        indices=pools[label]
        goal_n=cap if cfg["strategy"]=="balanced" else cfg["targets"].get(label,0)
        take=min(goal_n,len(indices))
        if take<=0:
            continue
        for j in range(take):
            idx=indices[((2*j+1)*len(indices))//(2*take)]
            chosen.setdefault(idx,[]).append(label)
    return chosen


def summarize(state,rows):
    cfg=state["config"]
    picked=selected(rows,cfg)
    cand_counts=dict(Counter(k for r in rows for k in r["classes"]))
    sel_counts=dict(Counter(k for labels in picked.values() for k in labels))
    hit_count=(cand_counts.get(cfg["labels"][0],0) if cfg.get("single_target") else len(rows))
    state.update(matched=len(rows),hit_count=hit_count,published=len(rows),selected_count=len(picked),
                 candidate_counts=cand_counts,selected_counts=sel_counts,
                 review_count=sum(bool(r.get("ambiguous")) for r in rows),
                 corrected=sum("corrected" in r for r in rows))
    return picked


def row_labels(row,labels,chosen):
    row["classes"]=chosen
    row["hits"]=[dict(label=name,region=True,priority=False,score=row["scores"][labels.index(name)],
                      box=[0,0,row["width"],row["height"]]) for name in chosen]
    row["score"]=max(h["score"] for h in row["hits"])
