"""Bind RO P1 target-only evidence to its original and independent observations. Offline only."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
import os
from pathlib import Path
import re
from urllib.parse import quote

import cv2
import numpy as np

if __package__:
    from . import tsr_p2_source as src
    from .tsr_p2_scene import hints, iou, overlap
else:
    import tsr_p2_source as src
    from tsr_p2_scene import hints, iou, overlap

require = src.require
N = 1060
REWORK = "0866cb0d860d716a1f91b35f4b423ec2a2cf431ee7bfdda1d5a96745f6489604"
OBS = "7c3ee922a32ea5f173dcac35591dfe43d745fe7ca2b9c330e984ad952c33efba"
CONTEXT = "82a50e04e78c300fb81827f3e5e5511383faed8695370bf22406baa04a24b16c"
ANALYSIS = "99b508a8a40d16559c1d4b5aad00fc25424847ef65ca8087a97600047b588076"
ADDITIONS = "9a4be4e97b8fad3075ee833dd959cd5f5d5ef89b96b3536c17e219c03f65a0cb"
BASE = "4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd"
CAM = "cam_st_x2f_front"
ARCHIVE = "RO-890de4a3-"
LEVELS = ("edit_contact", "supplement", "other_candidates", "no_other_proposal")


def index(rows, key="frame_id"):
    out = {}
    for row in rows:
        value = row[key]
        require(value not in out, "duplicate identity " + str(value))
        out[value] = row
    return out


def csv_rows(path, pin):
    return list(csv.DictReader(io.StringIO(src.checked(path, pin).decode("utf-8-sig"))))


def archive(root, total):
    m = src.package.readback(root)
    require(m["mode"] == "prelabel" and m["training_eligible"] is False
            and m["labels_complete"] is False and m["country"] == "RO"
            and m["frame_count"] == m["object_count"] == total, "not a sealed L2 package")
    return index(m["frames"])


def chain(root, ids):
    """A changed return ledger must be handled by the controlled returns path first."""
    receipt = json.loads(src.checked(root / "complete.json", OBS))
    identity = json.loads(src.checked(root / "identity.json", receipt["identity"]))
    require(identity["task_pin"] == src.TASK_PIN and identity["source_manifest"] == src.PIN
            and identity["independent"] == BASE and identity["count"] == N
            and identity["reserved"] == src.RESERVED and identity["smoke"] is False, "observation identity")
    out = {}
    for stage in ("independent", "delta"):
        doc = json.loads(src.checked(root / (stage + ".json"), receipt["files"][stage]))
        require(doc["identity"] == receipt["identity"], "foreign observation")
        out[stage] = doc["rows"]
    ed = json.loads(src.checked(root / "context.json", CONTEXT))
    require(ed["summary"]["observations"] == OBS and ed["summary"]["missing_truth"] == N,
            "context binding")
    out["context"] = ed["rows"]
    panels = json.loads(src.checked(root / "panels.json", ed["summary"]["panels"]))
    require(panels["identity"]["task_pin"] == src.TASK_PIN
            and panels["identity"]["source_manifest"] == src.PIN, "panel identity")
    out["panels"] = panels["rows"]
    gaps = json.loads(src.checked(root / "gaps.json",
                                 "f5c35762efe6aa6df493d1fd86a23de30cdfeed53c8b3e0432d76061edbb39f0"))
    summary = json.loads(src.checked(root / "summary.json",
                                    "a784b9385e0fe1cec0e1619d7f0c55ab48479241ccdc4a326b3d1fe04ace9120"))
    require(summary == dict(frames=N, tasks=N, gaps=N, verified=0, formal=[])
            and set(index(gaps)) == ids and all(g["reason"] == "missing_truth" for g in gaps),
            "return ledger changed")
    require(all(set(m) == ids for m in out.values()), "incomplete observation set")
    return out


def align(targets, detections, modified):
    """Join unique reciprocal candidates only. Retain ambiguous, duplicate and low-score boxes."""
    require(len(index(targets, "target_id")) == len(targets) > 0, "source candidates")
    require(sum(t["target_id"] == modified for t in targets) == 1, "unknown synthetic parent")
    pairs = []
    for d in detections:
        require(type(d["score"]) in (int, float) and .35 <= d["score"] <= 1, "bad score")
        pairs.append([(iou(t["box"], d["box"]), t["target_id"]) for t in targets])
    degree = Counter(tid for row in pairs for value, tid in row if value >= .5)
    evidence, paired = [], {}
    for i, (d, pairs_i) in enumerate(zip(detections, pairs)):
        top, tid = max(pairs_i)
        possible = sorted(t for value, t in pairs_i if value >= .5)
        if top < .15:
            category = "extra" if d["score"] >= .60 else "weak"
        elif top < .50:
            category = "partial_overlap"
        elif len(possible) != 1 or degree[tid] != 1:
            category = "ambiguous"
        else:
            category = "replacement_parent" if tid == modified else "unmodified"
            paired[tid] = i
        evidence.append(dict(d, association=category, nearest_target=tid, nearest_iou=round(top, 6),
                             possible_targets=possible, index=i))
    return evidence, paired


def decode(raw, meta):
    require(raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9"), "invalid JPEG")
    a = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    require(a is not None and a.shape == (meta["height"], meta["width"], 3), "source dimensions")
    return a


def local_delta(mask, maximum, box):
    a, b, c, d = box
    dx, dy = (c-a)//6, (d-b)//6
    return dict(pixels=cv2.countNonZero(mask[b:d, a:c]),
                core_pixels=cv2.countNonZero(mask[b+dy:d-dy, a+dx:c-dx]),
                core_size=(c-a-2*dx)*(d-b-2*dy), max_delta=int(maximum[b:d, a:c].max()))


def pixels(original, rendered, box, unchanged, independent=()):
    """Use the existing JPEG95 counterfactual so recoding noise is not labelled a replacement."""
    ok, jpeg = cv2.imencode(".jpg", original, [cv2.IMWRITE_JPEG_QUALITY, 95])
    require(ok and original.shape == rendered.shape, "JPEG control")
    ref = cv2.imdecode(jpeg, cv2.IMREAD_COLOR)
    planes = cv2.split(cv2.absdiff(ref, rendered))
    maximum = cv2.max(cv2.max(planes[0], planes[1]), planes[2])
    mask = cv2.compare(maximum, 24, cv2.CMP_GE)
    x, y, u, v = box
    changed = cv2.countNonZero(mask)
    inside = cv2.countNonZero(mask[y:v, x:u])
    require(inside > 0, "no changed pixels inside replacement")
    r, s, w, h = cv2.boundingRect(mask)
    for t in unchanged:
        observed = t["pixel_delta"]
        require(dict(local_delta(mask, maximum, t["box"]), target_id=t["target_id"]) == observed,
                "neighbor audit mismatch")
    for d in independent:
        d["pixel_delta"] = local_delta(mask, maximum, d["box"])
        d["overlap_px"] = overlap(box, d["box"])
    return dict(inside=inside, outside=changed-inside, bounds=[r, s, r+w, s+h],
                inside_ratio=round(inside/changed, 6),
                coverage_ratio=round(inside/((u-x)*(v-y)), 6))


def verify_meta(record, meta):
    frame = record["frame"]
    require(meta == dict(frame_id=frame["frame_id"], source_job=frame["source_job"],
                         timestamp_ms=frame["timestamp_ms"], camera=frame["camera"],
                         width=frame["width"], height=frame["height"],
                         path_sha256=src.digest(frame["path"].encode())),
            "frame metadata mismatch")
    require(frame["source_job"] == src.JOB and frame["country"] == "RO" and frame["camera"] == CAM
            and frame["sha256"] == meta["frame_id"] and frame["cut"] == .89
            and frame["model"] == "rc10m-front-v1-4178ea42ca6b-acb72cb22996"
            and re.search(r"[/]0916-(?:[1-9]|10)/", frame["path"])
            and ("_" + str(meta["timestamp_ms"]) + "_") in frame["path"], "source identity")
    obj, = record["objects"]
    require(obj["semantic_verified"] is False and obj["rc10m_check"]["matched"] is True
            and record["quality"]["detector"] == BASE and obj["visual_check"]["accepted"] is True
            and re.fullmatch("[a-f0-9]{64}", obj["material_sha256"]), "synthetic status")
    return obj


def rank(unchanged, independent, box):
    if (any(t["overlap_px"] or t["pixel_delta"]["pixels"] for t in unchanged)
            or any(d["association"] != "replacement_parent"
                   and (overlap(d["box"], box) or d["pixel_delta"]["pixels"]) for d in independent)):
        return LEVELS[0]
    if any(d["association"] not in ("replacement_parent", "unmodified") for d in independent):
        return LEVELS[1]
    return LEVELS[2] if unchanged else LEVELS[3]


def load_record(folder, entry, meta):
    raw = src.checked(folder / (meta["frame_id"] + ".json"), entry["json_sha256"])
    record = json.loads(raw)["record"]
    obj = verify_meta(record, meta)
    require(entry["image_sha256"] == record["image_sha256"], "rendered digest")
    return record, obj


def frame_audit(meta, entry, observations, sheet, p1, p2, sem, alternate):
    fid = meta["frame_id"]
    record, obj = load_record(p1 / src.PIN, entry, meta)
    frame, tid = record["frame"], obj["target_id"]
    tracks = record["track_evidence"]
    origin = decode(src.checked(p2 / "images" / (fid + ".jpg"), fid), meta)
    output = decode(src.checked(p1 / src.PIN / (fid + ".jpg"), record["image_sha256"]), meta)
    obs = observations["independent"][fid]
    ctx = observations["context"][fid]
    require(ctx["hints"] == hints(record, obs) and ctx["coverage"]["status"] == "missing_truth"
            and ctx["training_eligible"] is False, "observation join")
    aligned, paired = align(frame["targets"], obs, tid)
    delta = index(observations["delta"][fid], "target_id")
    unchanged, parent = [], None
    for target in frame["targets"]:
        item = dict(target, independent_index=paired.get(target["target_id"]))
        if target["target_id"] == tid:
            parent = item
            continue
        item["pixel_delta"] = delta.pop(target["target_id"])
        item["overlap_px"] = overlap(target["box"], obj["bbox"])
        unchanged.append(item)
    require(not delta and parent is not None, "neighbor count")
    affected = sum(t["overlap_px"] != 0 for t in unchanged)
    require(sheet["P1素材类别"] == obj["class"] and sheet["可训练"] == "否"
            and sheet["原标状态"] == "待人工原标" and sheet["国家"] == "RO"
            and int(sheet["未替换候选数"]) == len(unchanged) == ctx["coverage"]["remaining_targets"]
            and int(sheet["补检提示数"]) == len(ctx["hints"]["extra"])
            and int(sheet["邻框相交数"]) == affected == ctx["neighbor_overlap"], "spreadsheet join")
    alternative = None
    if alternate is not None:
        another, new = load_record(sem / REWORK, alternate, meta)
        require(sheet["专项类别"] == new["class"] and new["target_id"] == tid, "rework identity")
        alternative = dict(render_sha256=another["image_sha256"], synthetic=new,
                           same_pixels=another["image_sha256"] == record["image_sha256"])
    metric = pixels(origin, output, obj["bbox"], unchanged, aligned)
    flag = rank(unchanged, aligned, obj["bbox"])
    return dict(**meta, page=int(sheet["原标页序号"]), country="RO",
                sequence=re.search(r"/(0916-\d+)/", frame["path"]).group(1),
                source_sha256=fid, render_sha256=record["image_sha256"],
                source_detector=frame["model"], independent_detector=BASE,
                source_parent=parent, measured_source=record["measured_source"],
                synthetic=obj, track=tracks[tid], pixel_evidence=metric, neighbors=unchanged,
                original_independent=aligned, appearance=observations["panels"][fid],
                scene=dict(status=ctx["status"], flags=ctx["flags"], reason=ctx["reason"],
                           label=ctx["scene"]["label"], review_group=sheet["最终分组"],
                           review_note=sheet["处理结果"], p1_note=sheet["初筛"] + " · " + sheet["原因"]),
                alternate=alternative, review_queue=flag, label_scope="replacement_only",
                unknown_region="all_unverified_source_content",
                verified_truth=False, labels_complete=False, training_eligible=False)


def counts(rows):
    obs = [o for row in rows for o in row["original_independent"]]
    neighbors = [t for row in rows for t in row["neighbors"]]
    require(len({r["track"]["track_id"] for r in rows}) == len(rows), "duplicated track")
    require(len({r["render_sha256"] for r in rows}) == len(rows), "duplicated render")
    require(not any(r["training_eligible"] or r["verified_truth"] or r["labels_complete"]
                    for r in rows), "invalid status")
    watch = {}
    for key in ("unmodified", "extra", "weak", "ambiguous", "partial_overlap"):
        subset = [d for d in obs if d["association"] == key]
        watch[key] = {part: sum(d["pixel_delta"][part] > 0 for d in subset)
                      for part in ("pixels", "core_pixels")}
    return dict(frames=len(rows), source_manifest=src.PIN, task_pin=src.TASK_PIN,
                independent_box_contact=watch,
                independent_snapshot=OBS, context_snapshot=CONTEXT, alternate_manifest=REWORK,
                replacement_boxes=len(rows), approved_full_frames=0, training_eligible=0,
                source_shapes=dict(Counter(r["synthetic"]["shape"] for r in rows)),
                unchanged_candidates=len(neighbors), frames_with_neighbors=sum(bool(r["neighbors"]) for r in rows),
                overlapping_frames=sum(any(t["overlap_px"] for t in r["neighbors"]) for r in rows),
                affected_frames=sum(any(t["pixel_delta"]["pixels"] for t in r["neighbors"]) for r in rows),
                core_affected=sum(any(t["pixel_delta"]["core_pixels"] for t in r["neighbors"]) for r in rows),
                independent_count=len(obs), independent_match=dict(Counter(o["association"] for o in obs)),
                scene_screen=dict(Counter(r["scene"]["status"] for r in rows)),
                review_groups=dict(Counter(r["scene"]["review_group"] for r in rows)),
                alternates=sum(bool(r["alternate"]) for r in rows),
                new_alternates=sum(r["alternate"] is not None and not r["alternate"]["same_pixels"] for r in rows),
                primary_queue=dict(Counter(r["review_queue"] for r in rows)),
                minimum_in_box_pixels=min(r["pixel_evidence"]["inside"] for r in rows),
                minimum_inside_ratio=min(r["pixel_evidence"]["inside_ratio"] for r in rows),
                opencv=cv2.__version__)


def table(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["复核队列", "原标页序号", "原图SHA256", "合成SHA256", "合成类别", "合成框xyxy",
                     "原框独立定位", "未替换候选", "未替换已对齐", "补检强", "补检弱", "匹配存疑", "相交邻框",
                     "变化邻框", "独立定位变化框数（不含替换前唯一匹配）", "框内变化像素", "变化落入框内比例", "道路初筛", "专项复核结果（另版）", "全帧真值", "可训练"])
    labels = dict(zip(LEVELS, ["1 改动邻近候选", "2 有额外线索", "3 有其他检测", "4 未发现其他线索"]))
    states = dict(hold="疑似冲突", review="需要补证", supported="有场景支持")
    for r in sorted(rows, key=lambda item: (LEVELS.index(item["review_queue"]), item["page"])):
        group = Counter(d["association"] for d in r["original_independent"])
        writer.writerow([labels[r["review_queue"]], r["page"], r["frame_id"], r["render_sha256"],
                         r["synthetic"]["class"], str(r["synthetic"]["bbox"]), group["replacement_parent"],
                         len(r["neighbors"]), group["unmodified"], group["extra"], group["weak"],
                         group["partial_overlap"] + group["ambiguous"], sum(t["overlap_px"] > 0 for t in r["neighbors"]),
                         sum(t["pixel_delta"]["pixels"] > 0 for t in r["neighbors"]),
                         sum(d["pixel_delta"]["pixels"] > 0 for d in r["original_independent"]
                             if d["association"] != "replacement_parent"),
                         r["pixel_evidence"]["inside"], r["pixel_evidence"]["inside_ratio"],
                         states[r["scene"]["status"]], r["scene"]["review_note"], "缺失", "否"])
    return stream.getvalue().encode("utf-8-sig")


def viewer(rows, delivery, output):
    """Small local HTML; include metadata only, no URLs other than validated delivery paths."""
    def link(folder):
        path = Path(os.path.relpath(folder, output)).as_posix()
        return quote(path, safe="/.") + "/"

    paths = [link(delivery / (ARCHIVE + "P2-原标回流") / "images"),
             link(delivery / (ARCHIVE + "P1") / src.PIN), link(delivery / (ARCHIVE + "语义复核") / REWORK)]
    data = []
    for r in rows:
        alt = r["alternate"]
        data.append(dict(id=r["frame_id"], p=r["page"], q=LEVELS.index(r["review_queue"]), w=r["width"],
                         h=r["height"], target=r["synthetic"]["bbox"], orig=r["source_parent"]["box"],
                         cls=r["synthetic"]["class"], note=r["scene"]["review_note"], initial=r["scene"]["p1_note"],
                         other=[t["box"] for t in r["neighbors"]], delta=r["pixel_evidence"]["bounds"],
                         area=r["pixel_evidence"]["inside_ratio"],
                         ind=[[d["box"], d["family"], round(d["score"], 3), d["association"],
                               d["pixel_delta"]["pixels"]] for d in r["original_independent"]],
                         alt=[alt["synthetic"]["bbox"], alt["synthetic"]["class"]] if alt else None))
    blob = json.dumps([paths, data], separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    return (r"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>罗马尼亚 1060 帧 · 离线证据</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eff3f6;color:#182b3a;font:15px/1.6 "Microsoft YaHei",sans-serif}
main{max-width:1560px;margin:0 auto;padding:20px}h1{font-size:23px;margin:0 0 4px}small{color:#526578}
nav,footer{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin:14px 0}
select,input,button{font:inherit;padding:5px 9px;border-radius:7px;background:white;border:1px solid #c0ccd6;color:inherit}
button{cursor:pointer}button:hover{border-color:#0d728a}button:disabled{opacity:.4}input[type=number]{width:87px}
#pair{display:grid;grid-template-columns:1fr 1fr;gap:14px}
article,section{background:white;padding:12px;border:1px solid #d7e1eb;border-radius:10px;min-width:0}
section{margin-top:14px}canvas{display:block;width:100%;height:auto;background:#e1e8ed;cursor:zoom-in;margin:6px 0}
#links{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}a{color:#006677}
#hint{color:#954005}#hash{word-break:break-all}strong{font-weight:600}
@media(max-width:820px){#pair{grid-template-columns:1fr}main{padding:10px}}
</style><main><h1>罗马尼亚 · RC11 逐帧证据</h1>
<small>1,060 张原图与 P1 合成图。全部缺少经确认的全帧原标，仅做替换目标定位实验。独立模型给出的类别和分数只供排查。</small>
<nav><select aria-label="复核队列" id="q"></select><button id="prev">← 上一张</button><button id="next">下一张 →</button>
<label>原标页 <input type="number" id="page" min="1" max="1060"></label><span id="pos"></span>
<label><input id="marks" type="checkbox" checked>显示框</label><button id="zoom">放大替换目标</button>
<button id="alt" hidden>查看专项图</button></nav>
<div id="pair"><article><strong>同帧原图</strong>　<small>蓝色为替换前目标，黄色为其他候选，橙色虚线为独立检测。</small>
<canvas id="left" width="1280" height="720"></canvas><a id="src" target="_blank" rel="noopener">打开原图</a></article>
<article><strong id="caption">P1 合成图</strong>　<small>绿色为替换框，P1 灰白虚线为 JPEG95 对照变化范围。</small>
<canvas id="right" width="1280" height="720"></canvas><a id="dst" target="_blank" rel="noopener">打开合成图</a></article></div>
<section><strong id="title"></strong><div id="hint"></div><div id="links"></div>
<small>点检测项查看局部。独立检测项依次注明预测类别、分数、关联情况和相对空操作 JPEG95 的变化像素数。疑似重复框保留全部线索。</small></section>
<footer><a href="review.csv">下载复核表</a><a href="summary.json">查看统计</a><small id="hash"></small></footer>
</main><script>
const [paths,rows]=__DATA__, $=id=>document.getElementById(id)
const names=['改动邻近候选','额外检测线索','其他候选','未发现其他线索']
const kinds={replacement_parent:'对应原目标',unmodified:'对应其他候选',extra:'强补检',weak:'弱补检',partial_overlap:'部分重合',ambiguous:'多重重合'}
$('q').add(new Option('全部 '+rows.length,-1))
names.forEach((label,i)=>$('q').add(new Option(label+' '+rows.filter(r=>r.q===i).length,i)))
let list=rows, index=0, focus=null, alt=false, images=[], serial=0
function paint(){
 const r=list[index], k=alt?r.alt[0]:r.target
 const box=focus||[0,0,r.w,r.h], w=focus?Math.min(r.w,Math.max(220,3.8*(box[2]-box[0]),6*(box[3]-box[1]))):r.w
 const h=w*r.h/r.w,x=Math.max(0,Math.min(r.w-w,(box[0]+box[2]-w)/2)),y=Math.max(0,Math.min(r.h-h,(box[1]+box[3]-h)/2))
 $('zoom').textContent=focus?'查看整图':'放大替换目标'
 images.forEach((im,j)=>{
  const c=$(j?'right':'left'),ctx=c.getContext('2d'), scale=c.width/w
  ctx.clearRect(0,0,c.width,c.height)
  if(!im.complete||!im.naturalWidth)return
  ctx.drawImage(im,x,y,w,h,0,0,c.width,c.height)
  if(!$('marks').checked)return
  function rect(b,color,dash=false){
   ctx.setLineDash(dash?[9,6]:[]);ctx.strokeStyle=color;ctx.lineWidth=dash?2:3
   ctx.strokeRect((b[0]-x)*scale,(b[1]-y)*scale,(b[2]-b[0])*scale,(b[3]-b[1])*scale)
  }
  if(j){if(!alt)rect(r.delta,'#e6e9ef',true);rect(k,'#43ee77')}
  else{r.other.forEach(b=>rect(b,'#fbd843'));rect(r.orig,'#18abff');r.ind.forEach(d=>rect(d[0],'#ff8421',true))}
 })
}
function render(){
 const r=list[index], token=++serial
 $('prev').disabled=index===0;$('next').disabled=index===list.length-1
 $('page').value=r.p;$('pos').textContent=(index+1)+' / '+list.length
 $('alt').hidden=!r.alt;$('alt').textContent=alt?'切回 P1':'查看专项图'
 $('caption').textContent=alt?'专项图 · 另存版本':'P1 合成图'
 $('title').textContent=names[r.q]+' · '+(alt?r.alt[1]+' · 专项复核 · '+r.note:r.cls+' · P1 初筛 · '+r.initial)
 $('hint').textContent=alt?'专项图不重复计入 P1，变化像素统计仅针对 P1。':'P1 变化像素落入替换框的比例 '+(r.area*100).toFixed(1)+'% · 其他候选 '+r.other.length+' 个 · 专项复核结果（另版） · '+r.note
 $('hash').textContent='原图 SHA256 '+r.id
 $('links').replaceChildren()
 const action=(label,box)=>{const b=document.createElement('button');b.textContent=label;b.onclick=()=>{focus=box;paint()};$('links').append(b)}
 action('替换目标',r.orig)
 r.other.forEach((b,i)=>action('其他候选 '+(i+1),b))
 r.ind.forEach(d=>action([d[1],d[2],kinds[d[3]],'P1 变化 '+d[4]+'px'].join(' · '),d[0]))
 images=[paths[0],paths[alt?2:1]].map((path,j)=>{
  const im=new Image();im.onload=()=>{if(token===serial)paint()}
  im.onerror=()=>{if(token===serial)$('hint').textContent='图片读取失败，请核查相对路径及文件是否完整。'}
  im.src=path+r.id+'.jpg';$(j?'dst':'src').href=im.src;return im
 })
 paint()
}
function go(i){if(i>=0&&i<list.length){index=i;alt=false;focus=null;render()}}
$('q').onchange=()=>{list=$('q').value==='-1'?rows:rows.filter(r=>r.q===Number($('q').value));go(0)}
$('page').onchange=()=>{const p=Number($('page').value);if(Number.isInteger(p)&&p>=1&&p<=rows.length){$('q').value='-1';list=rows;go(p-1)}else $('page').value=list[index].p}
$('prev').onclick=()=>go(index-1);$('next').onclick=()=>go(index+1)
$('alt').onclick=()=>{alt=!alt;render()}
$('marks').onchange=paint
$('zoom').onclick=$('left').onclick=$('right').onclick=()=>{focus=focus?null:list[index].orig;paint()}
document.addEventListener('keydown',e=>{if(['INPUT','SELECT'].includes(e.target.tagName))return
 if(e.key==='ArrowLeft')go(index-1);if(e.key==='ArrowRight')go(index+1)})
const p=Number(location.hash.slice(1))
go(Number.isInteger(p)&&p>=1&&p<=rows.length?p-1:0)
</script></html>""").replace("__DATA__", blob).encode("utf-8")


def publish(rows, summary, output, delivery):
    output.mkdir(parents=True, exist_ok=False)
    details = b"".join(src.package._json(row) + b"\n" for row in rows)
    files = {"evidence.jsonl": details, "review.csv": table(rows), "index.html": viewer(rows, delivery, output)}
    for name, raw in files.items():
        with (output / name).open("xb") as f:
            f.write(raw)
        src.checked(output / name, src.digest(raw))
    summary["files"] = {name: src.digest(blob) for name, blob in files.items()}
    src.put(output / "summary.json", summary)


def audit(delivery, source, output, jobs=3):
    require(1 <= jobs <= 8 and not output.exists(), "use 1-8 workers and a fresh output")
    for parent in (source, delivery):
        require(parent.resolve() not in output.resolve().parents and output.resolve() != parent.resolve(),
                "output inside input")
    p1, p2, sem = (delivery / (ARCHIVE + k) for k in ("P1", "P2-原标回流", "语义复核"))
    meta = index(json.loads(src.checked(p2 / "frames.json", src.TASK_PIN)))
    ids = set(meta)
    require(len(ids) == N and {f.name for f in (p2 / "images").iterdir()} == {f + ".jpg" for f in ids},
            "original image count")
    extras = csv_rows(sem / "additional.csv", ADDITIONS)
    sheet = index(csv_rows(sem / "frames.csv", ANALYSIS), "原图SHA256")
    observed = chain(source, ids)
    require(set(sheet) == ids and all(int(sheet[f]["原标页序号"]) == i for i, f in enumerate(meta, 1)),
            "return page mismatch")
    expected = sorted((fid, d["target_id"], d["box"], d["family"], d["score"])
                      for fid, ctx in observed["context"].items() for d in ctx["hints"]["extra"])
    require(sorted((t["原图SHA256"], t["提示ID"], [int(t[k]) for k in "左上右下"], t["检测类别"],
                    float(t["分数"])) for t in extras) == expected, "supplements mismatch")
    primary = archive(p1 / src.PIN, N)
    alternate = archive(sem / REWORK, 30)
    require(set(primary) == ids and set(alternate) == {f for f in ids if sheet[f]["最终分组"] == "selected"},
            "wrong selected set")

    def process(fid):
        try:
            return frame_audit(meta[fid], primary[fid], observed, sheet[fid],
                               p1, p2, sem, alternate.get(fid))
        except Exception as exc:
            raise ValueError("page %s: %s" % (sheet[fid]["原标页序号"], exc)) from exc

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = list(pool.map(process, meta))
    summary = counts(rows)
    publish(rows, summary, output, delivery)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("delivery", "source", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    print(json.dumps(audit(**vars(args)), indent=2, sort_keys=True))
