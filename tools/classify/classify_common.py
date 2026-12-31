"""Shared, model-independent classification contract and deterministic selection."""
import hashlib
import json
import math
import os
from pathlib import Path
from collections import Counter
import tempfile

VERSION="classification-v1"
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
GLOSS["乡村道路"]="a local road in the countryside"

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
    labels=body.get("labels")
    if not isinstance(labels,list) or not 2<=len(labels)<=24:
        raise ValueError("请填写 2 到 24 个分类")
    labels=[text(v,40) for v in labels]
    if len({v.casefold() for v in labels})!=len(labels):
        raise ValueError("类别名称不能重复")
    scheme=text(body.get("scheme"),100)
    strategy=body.get("strategy","all")
    multi=body.get("multi",False)
    if strategy not in ("all","balanced","quota") or type(multi)!=bool:
        raise ValueError("分类策略无效")
    targets=body.get("targets",{})
    if strategy=="quota" and (not isinstance(targets,dict) or set(targets)!=set(labels) or
            any(type(n)!=int or not 1<=n<=1000000 for n in targets.values())):
        raise ValueError("请逐类填写正整数目标数")
    spec=body.get("interval")
    if not isinstance(spec,dict) or spec.get("unit") not in ("frame","s","min","h") or type(spec.get("value"))!=int or not 1<=spec["value"]<=9007199254740991:
        raise ValueError("请填写正整数抽帧间隔")
    multi_spec=dict(scheme=scheme,labels=labels,multi=multi)
    return dict(multi_spec,policy=VERSION,task_name=text(body.get("name") or "分类挖掘 · "+scheme,120),
                strategy=strategy,targets=targets if strategy=="quota" else {},
                review7b=body.get("review7b",True) is True,feedback=body.get("feedback",True) is True,
                scheme_id=digest([VERSION,multi_spec]),interval=spec,stride=spec["value"] if spec["unit"]=="frame" else 1,
                per_second=False,limit=0,goals={},target="",mode="object",project="",group="",group_name="分类挖掘",
                reuse_tags=False,expand=False,incremental=False,confidence=None)


def selected(rows,cfg):
    names=cfg["labels"]
    pools={name:[] for name in names}
    for i,r in enumerate(rows):
        for name in r["classes"]:
            pools[name].append(i)
    if cfg["strategy"]=="all":
        return {i:r["classes"] for i,r in enumerate(rows)}
    cap=min(map(len,pools.values()))
    chosen={}
    for label,indices in pools.items():
        take=cap if cfg["strategy"]=="balanced" else min(cfg["targets"][label],len(indices))
        for j in range(take):
            idx=indices[((2*j+1)*len(indices))//(2*take)]
            chosen.setdefault(idx,[]).append(label)
    return chosen


def summarize(state,rows):
    cfg=state["config"]
    picked=selected(rows,cfg)
    state.update(matched=len(rows),published=len(rows),selected_count=len(picked),
                 candidate_counts=dict(Counter(k for r in rows for k in r["classes"])),
                 selected_counts=dict(Counter(k for labels in picked.values() for k in labels)),
                 review_count=sum(bool(r.get("ambiguous")) for r in rows),
                 corrected=sum("corrected" in r for r in rows))
    return picked


def row_labels(row,labels,chosen):
    row["classes"]=chosen
    row["hits"]=[dict(label=name,region=True,priority=False,score=row["scores"][labels.index(name)],
                      box=[0,0,row["width"],row["height"]]) for name in chosen]
    row["score"]=max(h["score"] for h in row["hits"])
