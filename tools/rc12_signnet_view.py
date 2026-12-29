"""Render SignNet's two evaluation panels locally, without modifying any source."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def count(value):
    require(type(value) is int and value >= 0, "invalid count")
    return value


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate JSON key")
    return result


def metrics(tp, fp, fn, enabled=True):
    gt, predicted = tp + fn, tp + fp
    return dict(tp=tp, fp=fp, fn=fn, gt=gt, predicted=predicted,
                p=tp/predicted if predicted and enabled else None,
                r=tp/gt if gt and enabled else None)


def group_view(group, catalog, train):
    rows = group["classes"]
    require(rows.keys() <= catalog.keys(), "unexpected class")
    business = [k for k, v in catalog.items() if v["type"] == "business"]
    output = {}
    for code in catalog:
        row = rows.get(code)
        if row is None:
            output[code] = None
            continue
        counters = metrics(*(count(row[k]) for k in ("tp", "fp", "fn")),
                           enabled=bool(train.get(code)))
        errors = [(k, count(n)) for k, n in row["confusions"].items() if k != code]
        counters["errors"] = sorted([(k, n) for k, n in errors if n], key=lambda t: (-t[1], t[0]))
        output[code] = counters
    totals = metrics(*(count(group[k]) for k in ("tp", "fp", "fn")))
    for field in ("tp", "fp", "fn"):
        require(totals[field] == sum(output[k][field] for k in business if output[k]),
                "business class mismatch on " + field)
    require(count(group["gt"]) == totals["gt"], "business ground truth mismatch")
    n, correct = count(group["number_n"]), count(group["number_ok"])
    require(correct <= n, "invalid number denominator")
    if output["max_speed"]:
        require(n <= output["max_speed"]["gt"] and correct <= output["max_speed"]["tp"],
                "speed labels disagree with number counts")
    annotated = [k for k in business if output[k] and output[k]["gt"]]
    return dict(frames=count(group["frames"]), reported_gt=count(group["gt"]),
                number_n=n, number_ok=correct, number_rate=correct/n if n else None,
                labeled=len(annotated), hit=sum(output[k]["tp"] > 0 for k in annotated),
                rows=output, **totals)


def prepare(raw):
    report = json.loads(raw, object_pairs_hook=unique)
    catalog = {x["code"]: x for x in report["taxonomy"]}
    require(len(catalog) == len(report["taxonomy"]) == 36
            and "max_speed" in catalog and {"Other", "Hard_recog"} <= catalog.keys()
            and {k for k, v in catalog.items() if v["type"] != "business"} == {"Other", "Hard_recog"},
            "expected 34 business classes, Other and Hard_recog")
    require(len({v["source_id"] for v in catalog.values()}) == 36
            and all(type(v["source_id"]) is int and isinstance(v["cn_name"], str)
                    and (v["model_id"] is None or type(v["model_id"]) is int)
                    for v in catalog.values()), "invalid class mapping")
    train = report["train_counts"]
    require(train.keys() <= catalog.keys(), "unmapped training count")
    train = {code: count(n) for code, n in train.items()}
    panels = {}
    for panel in ("crop", "end_to_end"):
        groups = report["panels"][panel]
        require("all" in groups and all(k == "all" or re.fullmatch("[A-Z]{2}", k) for k in groups),
                "country key")
        panels[panel] = {k: group_view(g, catalog, train) for k, g in groups.items()}
    site = report.get("site_counts")
    if site is not None:
        require(len(site) == 3, "site counters")
        site = [count(n) for n in site]
    return dict(catalog=catalog, train=train, panels=panels, sha256=hashlib.sha256(raw).hexdigest(),
                site=site, checkpoint=report.get("checkpoint"))


def render(raw):
    data = json.dumps(prepare(raw), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return PAGE.replace("__REPORT__", data.replace("<", "\\u003c"))


def build(source, output):
    source, output = (Path(os.path.abspath(p)) for p in (source, output))
    require(os.name == "nt" and ctypes.windll.kernel32.GetDriveTypeW("C:\\") == 3
            and all(p.drive.upper() == "C:" and p.resolve() == p for p in (source, output)),
            "use local C drive")
    require(output.suffix.lower() == ".html" and not output.exists(), "new HTML path required")
    data = render(source.read_bytes()).encode("utf8")
    with output.open("xb") as handle:
        handle.write(data)
    require(output.read_bytes() == data, "report readback")
    print(output, len(data), hashlib.sha256(data).hexdigest())


PAGE = r"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SignNet · 标志分类与限速读数</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#193337;background:#f6f7f5;font:14px/1.6 "Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1330px;margin:auto;padding:30px 4vw 50px}
h1,h2,p{margin:0}h1{font-size:clamp(24px,3vw,32px);letter-spacing:-.04em}h2{font-size:19px}
.bar,.buttons,.metric{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.mark{font-size:12px;color:#1b7066;letter-spacing:2px;font-weight:bold}small,.muted{color:#54696b;font-size:13px}
button,select,input{font:inherit;color:inherit;background:white;border:1px solid #c9d5d2;border-radius:6px;padding:8px 12px;max-width:100%}
button,select,summary{cursor:pointer}select{font-weight:600}button:hover{border-color:#176b62}input{width:210px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr)) minmax(0,.86fr);gap:14px;margin:20px 0 12px}
.card{padding:17px 21px;border:1px solid #d9e2df;border-radius:10px;background:white;text-align:left;position:relative}
.card[aria-pressed=true]{background:#113c3c;color:white;border-color:#113c3c}
.card[aria-pressed=true] small{color:#d5eae6}
.title{font-size:15px;font-weight:700;display:flex;gap:5px;align-items:center;justify-content:space-between}
.metric{justify-content:flex-start;gap:24px;margin:4px 0 2px}.metric b{font-size:clamp(21px,2.1vw,29px);font-weight:600}
.metric span{display:flex;align-items:baseline;gap:6px}.metric em{font:13px sans-serif}
.numeric{background:#eaf0ec;border-color:#dfe9e2}.numeric .metric b{color:#0e6558}
#context{padding-left:12px;border-left:3px solid #cb8d3b;margin:15px 0 26px}
.buttons{gap:8px;justify-content:flex-start}.buttons>*{padding:6px 10px;font-size:13px}
.wrap{border:1px solid #dbe4df;border-radius:10px;background:white;overflow:auto;margin:12px 0;max-height:72vh}
table{border-collapse:separate;border-spacing:0;text-align:right;width:100%;min-width:920px}
td,th{padding:12px;white-space:nowrap;border-bottom:1px solid #e7ece9}
th{position:sticky;top:0;background:#e9eeeb;color:#47605d;z-index:2;font-size:13px}
th:first-child,td:first-child{position:sticky;left:0;text-align:left;padding-left:18px;width:29%;min-width:235px;white-space:normal}
th:first-child{z-index:3}td:first-child{background:white;z-index:1}
td:last-child,th:last-child{text-align:left;min-width:148px;padding-right:16px}
td:last-child{white-space:normal;font-size:13px;max-width:230px}
tr:hover td{background:#f6faf8}
.name{padding:0;background:none;color:#12665d;border:0;font-weight:700;text-align:left}
.code{display:block;font:11px/1.55 Consolas,monospace;overflow-wrap:anywhere;color:#5c7171}
.line{display:block;width:62px;height:3px;margin:4px 0 0 auto;background:#e3ebe7}.line i{display:block;height:100%;background:#458777}
.r i{background:#467aa0}.status{color:#975417}.error{color:#843c22}.detail td:first-child{position:static;background:#f2f7f4;padding:15px 20px;font-size:13px;line-height:1.9}
details{margin-top:17px;padding-top:12px;border-top:1px solid #d8e0dd}summary{font-weight:600}details p{margin-top:7px}code,#weights{overflow-wrap:anywhere}
#empty{padding:22px;text-align:center}#coverage{margin:8px 0;color:#496564}
@media(max-width:900px){.grid{grid-template-columns:1fr 1fr;gap:8px}.numeric{grid-column:1/-1}.card{padding:12px 14px}.metric{gap:8px}.title{font-size:14px}.card small{font-size:12px}main{padding:18px 12px}th:first-child,td:first-child{min-width:154px;max-width:164px}.buttons{width:100%}input{flex:1;min-width:130px}}
@media(max-width:480px){.grid{grid-template-columns:1fr}.card{padding:9px 14px}.metric{margin:0;gap:24px}.card .metric b{font-size:20px}}
@media print{main{padding:0}.wrap{max-height:none;overflow:visible}.buttons{display:none}table{min-width:0}td,th{font-size:10px;padding:3px;position:static!important}.line{width:36px}.card[aria-pressed=true],.card[aria-pressed=true] small{color:#123934}.card[aria-pressed=true]{border:2px solid #123934}}
</style>
<main>
<header class="bar"><div><div class="mark">TSR　/　RC12　·　SignNet</div>
<h1>交通标志分类与限速读数</h1></div>
<label>验证范围　<select id="country" aria-label="国家或全部"></select></label></header>
<p class="muted"><span id="countries"></span>旧验证集正例　·　34 项业务类别单独汇总　·　其他类和难辨牌另列</p>
<section class="grid" aria-label="选择下方表格的评测方式">
<button id="end_to_end" class="card" aria-pressed="true"></button>
<button id="crop" class="card" aria-pressed="false"></button>
<div class="card numeric" id="number"></div>
</section>
<p id="context"></p>
<div class="bar"><h2 id="heading"></h2><div class="buttons">
<select id="filter" aria-label="类别筛选"><option value="all">全部 36 项</option><option value="business">业务类别</option><option value="missed">有标注未命中</option><option value="missing">无验证标注</option><option value="noTrain">无训练样本</option><option value="extra">其他与难辨</option></select>
<input id="search" type="search" aria-label="按中文名或代码查找" placeholder="搜索中文名或代码"></div></div>
<p id="coverage" aria-live="polite"></p>
<div class="wrap" id="wrap" tabindex="0"><table>
<thead><tr><th>类别与代码</th><th>训练框</th><th>验证标注</th><th>预测框</th><th>正确框</th><th>精确率 P</th><th>召回率 R</th><th>主要错分去向</th></tr></thead>
<tbody id="rows"></tbody></table><div id="empty" hidden>当前条件下没有记录</div></div>
<p class="muted">点上方评测卡片切换表格，点类别名查看错分明细。训练框为全局数量，国家筛选只改变验证数据。横线表示无可用结果或无分母。</p>
<details open><summary>指标与标注范围</summary>
<p>原标框分类直接使用参考位置，端到端先由冻结的 RC10M 前视检测器找牌，再由 SignNet 分类，匹配要求 IoU ≥ 0.5。分类命中不要求读数正确。两种评测使用不同输入框，不宜把差异全部归因于漏检。</p>
<p>精确率为正确框数除以预测框数，召回率为正确框数除以验证标注框数。顶部按 34 个业务类别的总数计算，不含 Other 和 Hard_recog。无训练样本的类别保留计数，单项比率不作零分处理。</p>
<p>限速数字只统计有可信读数的最大限速原标框，必须类别和数字同时正确。端到端漏检计失败。结果不验证单位和现场合法性。</p>
<p id="site"></p><p>验证集只含既有正例，不能外推到无牌场景、全量道路或无标注国家。此次报告未获独立人工验收。这里不使用罗马尼亚专项预标作为验证真值，也不把过街牌直接归为 Warning_SideWalk。</p>
</details><details><summary>输入摘要与类别映射</summary>
<p id="weights"></p><p>输入报告 SHA256　<code id="digest"></code></p>
<p>按代码连接分类表和识别结果。展开类别可见原始 ID 与旧表模型 ID，旧表没有对应 ID 的项目仍按本次训练及验证记录展示。</p></details>
</main>
<script id="payload" type="application/json">__REPORT__</script>
<script>
'use strict';
(()=>{
const by=id=>document.getElementById(id),data=JSON.parse(by('payload').textContent);
const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const names={AT:'奥地利',BR:'巴西',CN:'中国',CZ:'捷克',DE:'德国',ID:'印度尼西亚',RU:'俄罗斯',SK:'斯洛伐克',TH:'泰国',RO:'罗马尼亚'};
const titles={crop:'原标框分类',end_to_end:'端到端识别'};
const panels=data.panels,catalog=data.catalog;
const keys=[...new Set([...Object.keys(panels.crop),...Object.keys(panels.end_to_end)])].filter(k=>k!=='all').sort();
const label=k=>k==='all'?'全部国家':k+' '+(names[k]||'');
const pct=x=>x==null?'—':(100*x).toFixed(1)+'%';
const num=x=>x==null?'—':x.toLocaleString('zh-CN');
const ratio=(x,c)=>x==null?'—':pct(x)+'<span class="line '+c+'"><i style="width:'+100*x+'%"></i></span>';
const destination=k=>['__unmatched__','__miss__','miss','missed','unmatched','__missed__','MISS'].includes(k)?'未匹配':catalog[k]?.cn_name||k;
let panel='end_to_end',opened=null;
function updateSummary(country,g){
 for(const [key,title] of Object.entries(titles)){
  const item=panels[key][country],card=by(key),active=key===panel;
  card.setAttribute('aria-pressed',active);
  card.innerHTML='<span class="title">'+title+'<small>'+(active?'当前表格':'查看分项')+'</small></span>'+
   '<span class="metric"><span><em>P</em><b>'+pct(item?.p)+'</b></span><span><em>R</em><b>'+pct(item?.r)+'</b></span></span>'+
   '<small>'+(item?num(item.tp)+' 正确 · '+num(item.predicted)+' 预测 · '+num(item.gt)+' 标注':'无此范围的评测')+'</small>';
 }
 by('number').innerHTML='<div class="title">限速数字正确率</div><div class="metric"><b>'+pct(g?.number_rate)+'</b></div><small>'+titles[panel]+' · '+(g?.number_n?num(g.number_ok)+' / '+num(g.number_n)+' 个可信读数':'无可信读数样本')+'</small>';
 const method=panel==='crop'?'在原标框内识别，不考核检测。':'冻结 RC10M 前视检测，再由 SignNet 分类。';
 by('context').textContent=g?label(country)+' · '+num(g.frames)+' 帧。'+method+' 最大限速中有 '+num(g.number_n)+' 个可信数字标注，原标最大限速共 '+num(g.rows.max_speed?.gt)+' 框。':'当前范围无对应记录。';
 by('heading').textContent=titles[panel]+' · 逐类结果';
}
function describe(x,row){
 const ids='原始 ID '+x.source_id+'　·　旧表模型 ID '+(x.model_id??'—');
 if(!row)return ids+'　·　无此类别的验证记录';
 const entries=row.errors.map(([k,n])=>esc(destination(k))+' × '+num(n));
 return ids+'　·　误检 '+num(row.fp)+'　·　漏检或错分 '+num(row.fn)+'<br>错分去向　'+
 (entries.join('　/　')||(row.fn?'输入未提供错分去向':row.gt?'无':'无验证标注'));
}
function render(){
 const country=by('country').value,g=panels[panel][country],filter=by('filter').value,q=by('search').value.trim().toLowerCase();
 updateSummary(country,g);
 let body='',n=0;
 for(const [code,x] of Object.entries(catalog)){
  const m=g?.rows[code],train=data.train[code]??0,active=code===opened;
  const match={all:true,business:x.type==='business',extra:x.type!=='business',missing:!m?.gt,missed:m?.gt>0&&train>0&&!m.tp,noTrain:!train};
  if(!match[filter]||!(x.cn_name+' '+code).toLowerCase().includes(q))continue;
  n++;
  const main=m?.errors[0];
  const result=!m?'无记录':!train?'无训练样本':!m.gt?'无验证标注':main?destination(main[0])+' × '+main[1]:m.fn?'去向未标明':'—';
  body+='<tr><td><button class="name" data-code="'+esc(code)+'" aria-expanded="'+active+'">'+(active?'− ':'＋ ')+esc(x.cn_name)+'</button><span class="code">'+esc(code)+'</span></td>'+
   '<td>'+num(train)+'</td><td>'+num(m?.gt)+'</td><td>'+num(m?.predicted)+'</td><td>'+num(m?.tp)+'</td>'+
   '<td>'+ratio(m?.p,'p')+'</td><td>'+ratio(m?.r,'r')+'</td><td class="'+(main?'error':'status')+'">'+esc(result)+'</td></tr>';
  if(active)body+='<tr class="detail"><td colspan="8">'+describe(x,m)+'</td></tr>';
 }
 by('rows').innerHTML=body;by('empty').hidden=n!==0;
 by('coverage').textContent=(g?'34 项业务类别中，'+g.labeled+' 项有验证标注，'+g.hit+' 项至少命中一次。':'')+' 当前显示 '+n+' / 36 项。';
}
function reset(){opened=null;by('wrap').scrollTop=0;render()}
by('country').innerHTML=['all',...keys].map(k=>'<option value="'+k+'">'+label(k)+'</option>').join('');
by('country').value='all';
by('digest').textContent=data.sha256;
if(keys.length)by('countries').textContent=keys.join(' · ')+'　/　';
if(data.checkpoint)by('weights').textContent='模型摘要　'+data.checkpoint;
if(data.site)by('site').textContent='全部国家的语义验证标注共 '+num(data.site[1])+' 框，旧检测参考共 '+num(data.site[2])+' 个正面框。两种标注口径不同，不能根据总数推断逐框重合率。';
for(const key of Object.keys(titles))by(key).onclick=()=>{panel=key;reset()};
by('country').onchange=()=>{by('filter').value='all';by('search').value='';reset()};
by('filter').onchange=reset;
by('filter').value='all';
by('search').oninput=reset;
by('rows').onclick=e=>{
 const key=e.target.dataset.code;
 if(key){opened=opened===key?null:key;render();[...by('rows').querySelectorAll('button')].find(b=>b.dataset.code===key)?.focus({preventScroll:true})}
};
render();
})();
</script></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.report, args.output)
