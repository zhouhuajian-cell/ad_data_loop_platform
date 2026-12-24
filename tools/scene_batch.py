"""Generate versioned review manifests from a scene recipe book."""
import argparse
import json
import time
from html import escape
from urllib.parse import urlencode, urlsplit
from contextlib import closing
from pathlib import Path

import perception_engine as engine
from perception_validation import digest, read_json
from scene_query import current, visual_encoder, visual_queries


def write_review(output, file, platform):
    if urlsplit(platform).scheme not in ("http","https") or not urlsplit(platform).netloc:
        raise ValueError("invalid platform URL")
    names=dict(pedestrians="前方多行人",pedestrian_gap="车间行人横移",cyclists="前方多骑行者",
               truck_front="前方货车",truck_follow="持续跟车",night_motorcycle="夜间远距摩托车",
               night_motorcycle_visual="夜间摩托车与前车",snow_rider="雪天骑行",urban_turn="城市急弯",
               near_1_6m="近距障碍物",speed_bump="减速带",construction_cones="施工锥桶",
               front_corridor="前方走廊车辆",approach="纵向接近",lateral_pedestrian="行人侧向移动",
               truck_stable_window="持续出现货车",two_wheels="骑行者",forklift="叉车",
               barrier="施工围挡与水马",bollard="路桩",debris="道路落物",speed_hump="减速丘")
    count=sum(len(r["events"]) for r in output.values())
    html=['''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>多场景候选复核</title><style>
    body{max-width:980px;margin:36px auto;padding:0 18px;background:#f3f6fa;color:#13293f;font:16px/1.65 system-ui}
    h1{margin-bottom:0}small,p{color:#48627a}details{background:white;padding:12px 20px;border-bottom:1px solid #dee6ed}
    summary{cursor:pointer;font-weight:bold}a{color:#00675c}span{float:right;color:#48627a}
    table{width:100%;border-collapse:collapse;text-align:left}td,th{padding:8px;border-bottom:1px solid #eee}
    </style><body><small>PerceptionSim · V5.5 RC2 · 人工复核</small>''',
          f'<h1>{count} 条待复核记录</h1>',
          '<p>同一片段可能命中不同场景。相似图仅用于检索，不代表目标已确认。点击关键帧回到原清洗页面，按表内范围核对上下文。帧号从 1 开始。需连接内网。</p>']
    for name,record in output.items():
        rows=record["events"]
        if digest(rows)!=record["events_sha256"]:
            raise ValueError("event report changed")
        html.append(f'<details><summary><span>{len(rows)} 条</span>{escape(names.get(name,name))}</summary>')
        cov=record.get("coverage",{})
        if cov.get("vector_fraction") is not None:
            html.append(f'<p>向量覆盖 {cov["indexed_frames"]}/{cov["frames"]} 帧（{cov["vector_fraction"]:.1%}），未建向量帧未参与检索。</p>')
        elif cov.get("skipped"):
            html.append(f'<p>缺有效物理观测 {cov["missing_metric"]}，缺时间戳 {cov["missing_time"]}，去重后 {cov["skipped"]}/{cov["clips"]} 个 Clip 不具备所需证据（{cov["skipped_fraction"]:.1%}）。</p>')
        if not rows:
            html.append('<p>无候选，可能缺少所需证据。</p></details>')
            continue
        html.append('<table><tr><th>原片段</th><th>关键帧</th><th>复核范围</th><th>上下文</th><th>来源</th></tr>')
        for e in rows:
            params=dict(tab="clips",id=e["uid"],frame=e["keyframe"])
            if e.get("form"):
                params.update(event=e["code"],fromFrame=e["start"],toFrame=e["end"],evidence=e["evidence_revision"])
            link=platform.rstrip("/")+"/v2/cleaning?"+urlencode(params)
            status="完整" if e["complete"] else "不足或时间未知"
            kind="相似图" if e["code"]=="visual" else "轨迹或场景规则"
            html.append(f'<tr><td>{escape(e["uid"][:10])}</td><td><a href="{escape(link)}" target="_blank" rel="noopener">第 {e["keyframe"]+1} 帧 ↗</a></td><td>{e["start"]+1}–{e["end"]+1}</td><td>{status}</td><td>{kind}</td></tr>')
        html.append("</table></details>")
    file.write_text("".join(html)+"</body></html>",encoding="utf-8")


def batch(index, source, book, limit=20, include_visual=False):
    if book["version"]!="1.0" or limit<1:
        raise ValueError("invalid recipe or budget")
    output={}
    def collect(name, events, start):
        if not name.isidentifier() or name in output:
            raise ValueError("invalid or duplicate recipe name")
        selected=json.loads(json.dumps(engine.select_events(events,limit),allow_nan=False))
        for e in selected:
            try:
                e["form"]=engine.feedback_request(e)
            except ValueError:
                pass
        current(source,selected)
        output[name]=dict(candidates=len(events),events=selected,events_sha256=digest(selected),
                          complete=sum(e["complete"] for e in selected),
                          index_version=index.version,review_only=True,
                          seconds=round(time.perf_counter()-start,4))
    for name,rule in book["queries"].items():
        start=time.perf_counter()
        collect(name,list(index.search(rule)),start)
        output[name]["coverage"]=index.coverage(rule=rule)
    if include_visual:
        model,version=visual_encoder()
        if not index.db.execute("SELECT 1 FROM vectors WHERE model=? LIMIT 1",(version,)).fetchone():
            raise ValueError("no embeddings for current version")
        for name,prompts in book["visual_prompts"].items():
            start=time.perf_counter()
            queries=visual_queries(model,prompts,[])
            events=list(index.visual_search(version,queries,name,limit*4))
            for e in events:
                e["visibility"]=e["similarity"]
            collect(name,events,start)
            output[name]["coverage"]=index.coverage(model=version)
    return output


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--book",type=Path,default=Path(__file__).resolve().parents[1]/"docs/scene_queries_v55.json")
    parser.add_argument("--source",type=Path,default=Path("/data/avsynth/state/clip_flow/clips.db"))
    parser.add_argument("--limit",type=int,default=20)
    parser.add_argument("--visual",action="store_true")
    parser.add_argument("--platform",help="optional site root for Clip review links")
    args=parser.parse_args()
    if not args.index.exists() or args.index.resolve()==args.source.resolve():
        parser.error("supply a separate existing index")
    book=read_json(args.book)
    with closing(engine.SceneIndex(args.index)) as idx:
        output=batch(idx,args.source,book,args.limit,args.visual)
    args.output.mkdir(parents=True,exist_ok=False)
    for name,result in output.items():
        result["book_sha256"]=digest(book)
        (args.output/(name+".json")).write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding="utf-8")
        print(name,result["candidates"],len(result["events"]),result["complete"])
    if args.platform:
        write_review(output,args.output/"review.html",args.platform)

