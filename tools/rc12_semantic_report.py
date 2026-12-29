"""Build an offline, country-filterable historical TSR classification report."""
from collections import Counter
import csv
import ctypes
import hashlib
from io import StringIO
import json
import math
import os
from pathlib import Path

GROUPS = {"external": ["AT", "CN", "CZ", "DE"], "development_holdout": ["BR", "ID", "RU", "TH"]}
GROUPS["pooled_8"] = GROUPS["external"] + GROUPS["development_holdout"]
COUNTRIES = GROUPS["pooled_8"] + ["SK"]
MISS = "__unmatched__"


def require(ok, context):
    if not ok:
        raise ValueError(context)


def ratio(a, b):
    return a / b if b else None


def metrics(gt, pred, tp):
    return dict(gt=gt, predicted=pred, tp=tp, fp=pred-tp, fn=gt-tp,
                p=ratio(tp, pred), r=ratio(tp, gt))


def compare(actual, expected, context):
    for key, value in expected.items():
        observed = actual[key]
        if observed == "":
            observed = None
        if value is None:
            require(observed is None, context + key)
        else:
            require(observed is not None and math.isclose(float(observed), value, abs_tol=1e-10),
                    context + key)


def summarize(cells, codes, matched=False):
    relevant = [(a, b, n) for (a, b), n in cells.items() if not matched or MISS not in (a, b)]
    return metrics(sum(n for a, b, n in relevant if a in codes),
                   sum(n for a, b, n in relevant if b in codes),
                   sum(n for a, b, n in relevant if a == b and a in codes))


def compile_report(taxonomy, summary, confusion, records):
    classes = taxonomy["classes"]
    business = {x["code"] for x in classes if x["type"] == "business"}
    codes = business | {"Other"}
    require(len(classes) == 36 and len(business) == 34
            and len({x["source_id"] for x in classes}) == 36
            and {x["code"] for x in classes} == codes | {"Hard_recog"}
            and {(x["code"], x["model_id"], x["type"]) for x in classes
                 if x["code"] in ("Other", "Hard_recog")}
            == {("Other", 0, "other"), ("Hard_recog", None, "hard_recog")}
            and {x["model_id"] for x in classes} == set(range(35)) | {None}
            and all((x["code"] == "Hard_recog") == (x["model_id"] is None) for x in classes)
            and taxonomy["provenance"]["model_sha256_lf"] == summary["taxonomy_sha256"]
            and summary["scope"].startswith("RC1 historical"), "taxonomy or release mismatch")
    scopes = {k: [k] for k in COUNTRIES}
    scopes.update(GROUPS)
    require(set(confusion) == set(COUNTRIES) and set(summary["results"]) == set(scopes), "countries")
    table = {(r["scope"], r["code"]): r for r in records}
    require(len(table) == len(records) == len(scopes)*35, "missing or duplicate records")
    for country, matrix in confusion.items():
        labels = matrix["labels"]
        require(len(labels) == len(set(labels)) and set(labels) <= codes and "Other" in labels,
                country + " labels")
        observed = set()
        for a, b, n in matrix["cells"]:
            require(a in codes | {MISS} and b in set(labels) | {MISS} and (a, b) not in observed
                    and not a == b == MISS and type(n) is int and n > 0, country + " cells")
            observed.add((a, b))
    reports = {}
    for key, countries in scopes.items():
        src = summary["results"][key]
        expected_split = next((name for name, members in GROUPS.items() if key in members),
                              "single_batch" if key == "SK" else key)
        require(src["split"] == expected_split and set(countries) == set(src["countries"])
                and src["frames"] == sum(summary["results"][k]["frames"] for k in countries),
                key + " membership")
        cells = Counter()
        for c in countries:
            for a, b, n in confusion[c]["cells"]:
                cells[a, b] += n
        e2e = summarize(cells, business)
        matched = summarize(cells, business, True)
        including = summarize(cells, codes, True)
        for field, counters in (("end_to_end_targets", e2e), ("matched_targets", matched),
                                ("matched_including_other", including)):
            compare(src[field], counters, key + " " + field)
        rows = {}
        for item in classes:
            code = item["code"]
            if code not in codes:
                continue
            r = table[key, code]
            heads = [c for c in countries if code in confusion[c]["labels"]]
            require(int(r["id"]) == item["model_id"] and r["name"] == item["cn_name"]
                    and r["split"] == src["split"] and int(r["head_count"]) == len(heads)
                    and set(r["head_countries"].split()) == set(heads), key + " " + code)
            all_boxes = summarize(cells, {code})
            pairs = summarize(cells, {code}, True)
            compare(r, all_boxes, key + " " + code)
            compare(r, {"matched_" + k: v for k, v in pairs.items()}, key + " " + code)
            errors = sorted([(b, n) for (a, b), n in cells.items() if a == code and b != a],
                            key=lambda x: (-x[1], x[0]))
            rows[code] = dict(all=all_boxes, pairs=pairs, heads=heads, errors=errors)
        coverage = dict(targets_with_head=sum(bool(rows[c]["heads"]) for c in business),
                        targets_with_gt=sum(rows[c]["all"]["gt"] > 0 for c in business),
                        targets_with_tp=sum(rows[c]["all"]["tp"] > 0 for c in business))
        compare(src, coverage, key + " coverage")
        reports[key] = dict(countries=countries, frames=src["frames"], split=src["split"],
                            all=e2e, pairs=matched, including=including, rows=rows, **coverage)
    return dict(classes=classes, reports=reports, release=summary["release"],
                reference=summary["reference_sha256"], version=taxonomy["version"])


def load(audit, config):
    paths = [audit / f for f in ("classes.csv", "summary.json", "confusion.json")] + [config]
    require(all(p.resolve() == p for p in paths), "indirect input")
    data = [p.read_bytes() for p in paths]
    payload = compile_report(json.loads(data[3]), json.loads(data[1]), json.loads(data[2]),
                             list(csv.DictReader(StringIO(data[0].decode("utf-8-sig")))))
    payload["digests"] = {p.name: hashlib.sha256(raw).hexdigest() for p, raw in zip(paths, data)}
    return payload


def html(payload):
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return PAGE.replace("__PAYLOAD__", data.replace("<", "\\u003c"))


def main():
    root = Path.home() / "ADLoop"
    audit = root / "rc11-private/rc12/semantic-audit"
    config = root / "hard-audit/configs/tsr/rc12_36.json"
    require(os.name == "nt" and root.drive.upper() == "C:"
            and ctypes.windll.kernel32.GetDriveTypeW(root.anchor) == 3
            and audit.resolve() == audit, "use local C drive")
    data = html(load(audit, config)).encode("utf8")
    out = audit / "index.html"
    if not out.exists():
        with out.open("xb") as stream:
            stream.write(data)
    require(out.resolve() == out and out.read_bytes() == data, "existing report differs")
    print(out, len(data), hashlib.sha256(data).hexdigest())


PAGE = r"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TSR 36 项语义识别｜RC1 历史评测</title>
<style>
*{box-sizing:border-box}body{font:14px/1.55 "Microsoft YaHei",sans-serif;margin:0;background:#f5f6f4;color:#162f39;font-variant-numeric:tabular-nums}
main{max-width:1510px;margin:auto;padding:24px 4vw 48px}h1,h2,p{margin:0}h1{font-size:clamp(24px,3vw,34px);letter-spacing:-1px}
header,.bar,.line,.tools{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.kicker{color:#11675f;font-size:12px;letter-spacing:2px;font-weight:bold;margin-bottom:5px}
small,.muted{color:#526872;font-size:12px}.intro{margin:8px 0 18px;color:#455861}.intro strong{color:#93420d}
select,input,button{background:white;border:1px solid #cbd6d6;border-radius:6px;color:inherit;font:inherit;padding:8px 12px;max-width:100%}
button,select,summary{cursor:pointer}button:hover{background:#e3f2ee}select{font-weight:bold}button[aria-pressed=true]{background:#184a4a;color:white;border-color:#184a4a}
.summary{display:grid;grid-template-columns:1.05fr 1fr 1fr;gap:1px;background:#dae2df;border:1px solid #dae2df;border-radius:11px;overflow:hidden}
.card{background:white;padding:16px 20px}.card:first-child{background:#123a3e;color:white}.card:first-child small{color:#d7ece7}
.score{display:flex;gap:clamp(15px,3vw,56px);margin:5px 0;font-size:24px;font-weight:700}.score em{font:13px sans-serif;margin-right:6px}
.note{margin:12px 0 24px;border-left:3px solid #bd7526;padding:4px 12px;line-height:1.8}
h2{font-size:19px}.tools{justify-content:flex-start;margin:12px 0;gap:6px}.tools button{font-size:13px;padding:6px 10px}.tools input{margin-left:auto;width:235px;padding:6px 10px}
.wrap{overflow:auto;max-height:73vh;background:white;border:1px solid #dce3e2;border-radius:9px}
table{border-collapse:separate;border-spacing:0;width:100%;min-width:1040px;font-size:13px}
td,th{text-align:right;padding:10px 9px;border-bottom:1px solid #e5ebe7;white-space:nowrap}
th{position:sticky;top:0;background:#e7edeb;z-index:2;color:#36515a;font-size:12px}td:first-child,th:first-child{text-align:left;padding-left:16px;position:sticky;left:0;z-index:1}
td:first-child{background:#fff;white-space:normal;width:26%;min-width:224px}th:first-child{z-index:3}td:last-child,th:last-child{padding-right:15px}
tbody tr:hover td{background:#f1f7f5}.code{display:block;color:#607881;font:11px/1.45 Consolas,monospace;overflow-wrap:anywhere}
.sep{border-left:1px solid #e3e9e5}.tag{border-radius:4px;display:inline-block;padding:2px 6px;font-size:12px;background:#edf1f2;color:#485e68}.warn{background:#fff1dd;color:#8c460a}.good{background:#e3f3eb;color:#116451}
.track{display:block;width:58px;height:3px;background:#e9eeee;margin:4px 0 0 auto}.track i{display:block;height:100%;background:#168578}.pair i{background:#5b7da6}
.details td:first-child{position:static;background:#f3f7f6;line-height:1.8;padding:12px 18px}.expand{font-weight:bold;border:0;padding:0;color:#175c5a;text-align:left}
.legend{margin-top:10px}.foot{margin-top:22px;display:grid;gap:10px}details{border-top:1px solid #d5deda;padding-top:10px}
summary{font-weight:bold}details p{margin-top:7px}code{overflow-wrap:anywhere}.empty{padding:25px;text-align:center}a{color:#105e5a}
@media(max-width:800px){main{padding:18px 12px}.summary{grid-template-columns:1fr}.card{padding:11px 15px}.tools input{width:100%}.score{font-size:21px;margin:0}td:first-child{min-width:148px;max-width:158px}.wrap{max-height:75vh}}
@media print{body{background:white}main{padding:0}.wrap{overflow:visible;max-height:none}table{min-width:0}td,th{padding:3px;font-size:10px;position:static!important}.tools{display:none}.track{width:35px}.summary{grid-template-columns:repeat(3,1fr)}.card:first-child{color:#162f39}.card:first-child small{color:#364c52}tr{break-inside:avoid}}
</style>
<main>
<header><div><div class="kicker">TSR　/　RC1 历史评测</div><h1>36 项交通标志语义识别</h1></div>
<label>国家或分组　<select id="scope" aria-label="国家或分组"></select></label></header>
<p class="intro">原始表含 34 项业务类别、其他类 Other 和难辨数字牌 Hard_recog。旧模型仅输出前 35 类。<strong>本页不能用于判断当前 RC12 的准确率。</strong></p>
<section id="summary" class="summary" aria-live="polite"></section>
<div class="note" id="note"></div>
<div class="bar"><h2>逐项识别结果</h2><span id="count" class="muted" aria-live="polite"></span></div>
<div class="tools" id="filters"><input type="search" id="search" placeholder="查中文名、代码、原始或模型 ID" aria-label="查找类别"></div>
<div class="wrap" id="wrap" tabindex="0">
<table><thead><tr><th>类别与代码 · 点名称看误识别</th><th>原始 ID</th><th>模型 ID</th><th>样本框</th><th>预测框</th><th>正确框</th><th class="sep">端到端 P</th><th>端到端 R</th><th class="sep">匹配样本</th><th>分类 P</th><th>分类 R</th><th>覆盖情况</th></tr></thead>
<tbody id="rows"></tbody></table><div id="empty" class="empty" hidden>没有符合条件的类别。可切换筛选或清空搜索。</div></div>
<p class="muted legend">P 为精确率，R 为召回率。绿色条显示端到端结果，蓝色条只计算匹配框。横线表示无分母或未评测。样本按框计数，小样本结果波动大。</p>
<div class="foot">
<details open><summary>如何理解这些数字</summary>
<p>端到端 P = 正确框 ÷ 预测框，端到端 R = 正确框 ÷ 参考样本框。分类 P、R 只在已配对的检测框与参考框中计算，分母分别为匹配预测框、匹配样本框。点击类别名可查看分母、错分去向与未匹配数。</p>
<p>顶部指标汇总 34 项业务类别的框数后计算，不含 Other 与 Hard_recog。Other 与业务类别间的混淆仍会产生误检或漏检。下方筛选只改变表格。分类头覆盖表示国家模型可输出该类别，不能据此判断识别正确。</p>
<p>Hard_recog 是原始表中的难辨数字牌，旧模型没有对应输出 ID。最大限速命中仅说明类别正确，无法证明读数和单位正确。罗马尼亚过街牌专项不自动归为 Warning_SideWalk。原始 ID 取自工具字典，原始需求文件尚未核实。</p>
</details>
<details><summary>评测范围与文件校验</summary>
<p>外部组为奥地利、中国、捷克、德国。开发留出组为巴西、印度尼西亚、俄罗斯、泰国。八国汇总混合两组。斯洛伐克仅单批，单列展示。罗马尼亚缺少对应的旧分类头和评测记录。</p>
<div id="proof"></div><p><a href="classes.csv">逐类 CSV</a>　<a href="summary.json">评测汇总</a>　<a href="confusion.json">混淆矩阵</a></p>
</details></div>
</main>
<script type="application/json" id="dataset">__PAYLOAD__</script>
<script>
'use strict';
const data=JSON.parse(document.getElementById('dataset').textContent);
const el=id=>document.getElementById(id);
const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const names={pooled_8:'八国汇总',external:'外部四国',development_holdout:'开发留出四国',AT:'AT 奥地利',BR:'BR 巴西',CN:'CN 中国',CZ:'CZ 捷克',DE:'DE 德国',ID:'ID 印度尼西亚',RU:'RU 俄罗斯',SK:'SK 斯洛伐克 · 单批',TH:'TH 泰国',RO:'RO 罗马尼亚 · 无分类头'};
const codeNames=Object.fromEntries(data.classes.map(x=>[x.code,x.cn_name]));
const groups={all:'全部',business:'业务类别',missing:'无样本',nohead:'无分类头覆盖',missed:'有样本未命中',extra:'其他与难辨'};
let filter='all',opened=null;
const pct=n=>n==null?'—':(100*n).toFixed(1)+'%';
const score=m=>'<div class="score"><span><em>P</em>'+pct(m?.p)+'</span><span><em>R</em>'+pct(m?.r)+'</span></div>';
const bar=(v,kind='')=>v==null?'—':pct(v)+'<span class="track '+kind+'"><i style="width:'+100*v+'%"></i></span>';
function overview(k,r){
 const a=r?.all,b=r?.pairs;
 const title=esc(names[k])+(r?' · '+r.frames+' 帧':' · 未评测');
 el('summary').innerHTML='<div class="card">'+title+'<div class="score">'+(r?r.targets_with_tp+' / 34 项至少命中一次':'无可用结果')+'</div><small>'+
 (r?r.targets_with_head+' 项有分类头覆盖　'+r.targets_with_gt+' 项有样本':'旧版未提供该国分类头')+'</small></div>'+
 '<div class="card">端到端 · 检测及分类'+score(a)+'<small>'+(r?a.tp+' 正确 / '+a.predicted+' 预测 / '+a.gt+' 样本':'无检测分类对照结果')+'</small></div>'+
 '<div class="card">已匹配框 · 分类'+score(b)+'<small>'+(r?b.tp+' 正确 / '+b.predicted+' 匹配预测 / '+b.gt+' 匹配样本':'无可用配对数据')+'</small></div>';
 const label={pooled_8:'外部与开发留出合并，排除 SK 单批和 RO。',single_batch:'SK 仅有一个批次，不纳入八国汇总。',external:'外部组，结果只代表当前参考样本。',development_holdout:'开发留出组，不能代表独立外部表现。'};
 el('note').textContent=r?label[r.split]+'业务类别中，'+(34-r.targets_with_gt)+' 项没有样本，'+(r.targets_with_gt-r.targets_with_tp)+' 项有样本但未命中。'+(r.countries.length>1?'　范围 '+r.countries.join(' · '):''):'RO 无独立分类头。30 张过街牌和限速牌专项预标不计入此评测；过街牌不能直接映射为 Warning_SideWalk。';
}
function status(x,m){
 if(x.type==='hard_recog')return ['无模型 ID',''];
 if(!m)return ['未评测',''];
 if(!m.heads.length)return ['无分类头'+(!m.all.gt?' · 无样本':''),'warn'];
 if(!m.all.gt)return ['无样本',''];
 if(!m.all.tp)return [m.all.predicted?'未命中':'无预测','warn'];
 return [x.type==='other'?'其他类':'已命中','good'];
}
function detail(x,m){
 if(!m)return x.type==='hard_recog'?'难辨牌无独立模型 ID，不能从 Other 倒推出其分类表现。':'RO 在这份旧评测中没有对应分类头或样本。';
 const err=m.errors.map(([code,n])=>(code==='__unmatched__'?'未匹配':esc(codeNames[code]))+' × '+n);
 return '支持该类的国家 '+(m.heads.join('、')||'无')+'　｜　匹配预测框 '+m.pairs.predicted+'　｜　端到端误检 '+m.all.fp+'，漏检或错分 '+m.all.fn+
 '<br>参考样本未命中的去向　'+(err.join('　·　')||(m.all.gt?'无':'无样本'))+
 (x.type==='other'?'<br>其他类不计入 34 项业务类别汇总。':'');
}
function render(){
 const k=el('scope').value,r=data.reports[k],q=el('search').value.trim().toLowerCase();
 overview(k,r);
 let body='',n=0;
 for(const x of data.classes){
  const m=r?.rows[x.code],a=m?.all,b=m?.pairs;
  const match={all:true,business:x.type==='business',missing:m&&a.gt===0,nohead:x.type!=='hard_recog'&&!m?.heads.length,missed:a?.gt>0&&!a.tp,extra:x.type!=='business'};
  if(!match[filter]||(q&&!((x.cn_name+' '+x.code).toLowerCase().includes(q)||String(x.source_id)===q||String(x.model_id)===q)))continue;
  n++;
  const [msg,state]=status(x,m),active=opened===x.source_id;
  body+='<tr><td><button class="expand" data-key="'+x.source_id+'" aria-expanded="'+active+'">'+(active?'− ':'＋ ')+esc(x.cn_name)+'</button><span class="code">'+esc(x.code)+'</span></td>'+
  '<td>'+x.source_id+'</td><td>'+(x.model_id??'—')+'</td><td>'+(a?.gt??'—')+'</td><td>'+(a?.predicted??'—')+'</td><td>'+(a?.tp??'—')+'</td>'+
  '<td class="sep">'+bar(a?.p)+'</td><td>'+bar(a?.r)+'</td><td class="sep">'+(b?.gt??'—')+'</td><td>'+bar(b?.p,'pair')+'</td><td>'+bar(b?.r,'pair')+'</td>'+
  '<td><span class="tag '+state+'">'+msg+'</span></td></tr>';
  if(active)body+='<tr class="details"><td colspan="12">'+detail(x,m)+'</td></tr>';
 }
 el('rows').innerHTML=body;el('count').textContent='显示 '+n+' / 36 项';el('empty').hidden=n!==0;
 for(const btn of document.querySelectorAll('[data-filter]'))btn.setAttribute('aria-pressed',btn.dataset.filter===filter);
}
function refresh(){opened=null;el('wrap').scrollTop=0;render()}
el('scope').innerHTML=Object.entries(names).map(([v,n])=>'<option value="'+v+'">'+n+'</option>').join('');
el('scope').value='pooled_8';
el('filters').insertAdjacentHTML('afterbegin',Object.entries(groups).map(([k,v])=>'<button data-filter="'+k+'">'+v+'</button>').join(''));
el('scope').onchange=()=>{filter='all';el('search').value='';refresh()};
el('search').oninput=refresh;
el('filters').onclick=e=>{if(e.target.dataset.filter){filter=e.target.dataset.filter;refresh()}};
el('rows').onclick=e=>{if(e.target.dataset.key){const id=+e.target.dataset.key;opened=opened===id?null:id;render();el('rows').querySelector('[data-key="'+id+'"]').focus({preventScroll:true})}};
el('proof').innerHTML=Object.entries({'分类表版本':data.version,'RC1 发布摘要':data.release,'参考集摘要':data.reference,...data.digests}).map(([k,v])=>'<p>'+esc(k)+'　<code>'+esc(v)+'</code></p>').join('');
render();
</script></html>"""


if __name__ == "__main__":
    main()
