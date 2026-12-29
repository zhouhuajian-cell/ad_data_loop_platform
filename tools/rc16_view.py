"""Offline comparison against RC15 (P), with reconciled target traces."""
import argparse
import csv
import io
import json
import math
from collections import Counter
from pathlib import Path

if __package__:
    from .rc15_view import BANDS, TOTALS, RARE, REGIONS, esc, frame_counts, output_path, stats
else:
    from rc15_view import BANDS, TOTALS, RARE, REGIONS, esc, frame_counts, output_path, stats


def traces(data, rows):
    ids = set()
    compact = []
    for r in rows:
        key = r['sha'], r['index']
        if key in ids or r['cc'] not in ('AT', 'CZ'):
            raise ValueError('invalid or duplicate trace')
        ids.add(key)
        matches = r['match']
        if r['old'] is not bool(matches['P']) or not data.keys() <= matches.keys():
            raise ValueError('RC15 or candidate trace missing')
        best = r.get('best')
        if best is not None and (type(best) not in (float, int) or not math.isfinite(best)):
            raise ValueError('invalid score')
        compact.append([r['cc'], *key, r['truth'], best, r['old'],
                        {k:v[1] if v else None for k,v in matches.items()}, r['box']])
    if sum(not r[5] and r[4] is not None for r in compact) != 93:
        raise ValueError('expected 93 missed targets with proposals')
    for k,groups in data.items():
        for cc in ('AT','CZ','all'):
            ref = groups[cc]['combined']['DETECT']
            vals = [r for r in compact if cc=='all' or r[0]==cc]
            if len(vals)!=ref['gt'] or sum(r[6][k] is not None for r in vals)!=ref['tp_gt']:
                raise ValueError(f'trace drift {cc}/{k}')
    return compact


def build(src, trace, folder):
    dest = output_path(folder)
    raw = json.loads(Path(src).read_bytes())
    cats = {r['code']:r['cn_name'] for r in raw['taxonomy']}
    if len(cats)!=36 or not set(RARE) <= cats.keys():
        raise ValueError('expected project taxonomy')
    hold = raw['panels']['hold']['data']
    if not {'P','candidate'} <= hold.keys():
        raise ValueError('missing reference or candidate')
    rows = traces(hold, json.loads(Path(trace).read_bytes()))
    names = dict(raw['modes'], P='RC15')
    packed = dict(cats=cats, totals=TOTALS, rare=RARE, regions=REGIONS, modes=names,
                  bands=BANDS, panels={}, trace=rows)
    logs = {k:io.StringIO(newline='') for k in ('comparison','trace','empty')}
    detail, targets, empty = [csv.writer(s) for s in logs.values()]
    ident = ['数据来源','地区','方案','名称']
    fields = ['应检','预测','找到原标','正确预测','已定位','P%','R%']
    detail.writerow(ident+['原图尺寸','类别代码','牌义']+['RC15 '+x for x in fields]+fields+['ΔP 百分点','ΔR 百分点'])
    targets.writerow(['地区','图片摘要','原标序号','原框 xyxy','原标类别','RC15 已定位','原漏检有候选','最佳分数','对比方案','现定位','现类别','类别一致','原定位丢失'])
    empty.writerow(ident+['总帧数','无中近景原标','RC15 检出帧','RC15 检出率%','现检出帧','现检出率%'])
    for cc,sid,idx,gt,score,old,found,box in rows:
        for mode in hold:
            pred = found[mode]
            targets.writerow(map(esc,[cc,sid,idx,json.dumps(box),gt,int(old),int(not old and score is not None),
                                 score,mode,int(pred is not None),pred,int(pred==gt) if pred else None,int(old and pred is None)]))
    for key,panel in raw['panels'].items():
        all_data = panel['data']
        base = all_data['P']
        title = panel.get('title',key)
        if key=='hold':
            title = '奥捷历史回放'
        note = panel.get('note','')
        if key=='hold':
            note='沿用 RC15 的奥捷 400 帧，已用于问题诊断，非新独立验收。'
        if key=='fresh':
            note='捷克同一夜间静止场景，60 帧相关，不能度量召回或代表 60 条道路。'
        detection_only=key in ('road','fresh')
        section=packed['panels'][key]=dict(title=title, note=note, only=detection_only, sets={})
        counts=panel.get('counts',{})
        for mode,regions in all_data.items():
            out = section['sets'][mode]={}
            for cc,values in regions.items():
                addr=[key,cc,mode,names[mode]]
                a,b=[frame_counts(counts.get(m,{}),cc) for m in ('P',mode)]
                if a and b and a[:2]!=b[:2]:
                    raise ValueError('frame drift')
                if a and b:
                    empty.writerow(map(esc,addr+a+b[2:]))
                out[cc]={'frames':b}
                for band in BANDS:
                    if band not in values:
                        continue
                    dst = out[cc][band]={}
                    for code,label in ({'DETECT':TOTALS['DETECT']} if detection_only else {**TOTALS,**cats}).items():
                        u,v=[stats(g.get(code)) if code!='Hard_recog' else None for g in (base[cc][band],values[band])]
                        if u and v and u[0]!=v[0]:
                            raise ValueError('ground-truth drift')
                        dst[code]=v
                        delta=[v[i]-u[i] if u and v and None not in (u[i],v[i]) else None for i in [5,6]]
                        detail.writerow(map(esc,addr+[BANDS[band],code,label]+(u or [None]*7)+(v or [None]*7)+delta))
    payload=json.dumps(packed, allow_nan=False, ensure_ascii=False, separators=(',',':')).replace('<',r'\u003c')
    dest.mkdir(parents=True)
    for name,log in logs.items():
        (dest/(name+'.csv')).write_bytes(log.getvalue().encode('utf-8-sig'))
    (dest/'index.html').write_text(PAGE.replace('__DATA__',payload), encoding='utf8')
    return dest


PAGE = """<!doctype html><html lang="zh-CN"><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>RC16 · 奥捷候选复核</title>
<style>
*{box-sizing:border-box}body{background:#eff4f6;color:#162f40;margin:0;font:15px/1.55 system-ui,"Microsoft Yahei",sans-serif;font-variant-numeric:tabular-nums}
header{background:#103c47;color:white;padding:24px max(4%,calc(50% - 610px))}
main{max-width:1220px;margin:20px auto 70px;width:92%}h1{font-size:27px;margin:8px 0}h2{font-size:21px;margin:24px 0 8px}h3{font-size:18px;margin:0 0 10px}
a{color:#006d67;margin-right:18px}header a{color:#a0efde}p,small{color:#516873}p{margin:8px 0}small{display:block}
select,input,button{font:inherit;padding:7px 12px;background:white;color:#193d48;border:1px solid #a3bcc5;border-radius:7px;max-width:100%}
button,select,summary{cursor:pointer}button:hover,button.on{background:#154e56;color:white}
aside{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0}
#hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));gap:14px}
article,section{padding:18px;background:white;border-radius:12px;border:1px solid #d2dfe3}
#hero article{border-top:4px solid #20686d}.flex{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(123px,1fr));gap:8px}
strong{font-size:25px;display:block;color:#0c3745}em{font-style:normal;font-size:14px}.up{color:#00775a}.down{color:#b04620}
.track{background:#dfebee;height:7px;position:relative;border-radius:5px;margin:8px 0}.track b{position:absolute;inset:0 auto 0 0;background:#118279;border-radius:4px}.track i{position:absolute;top:-3px;height:13px;width:2px;background:#da7800}
.sc{overflow:auto;max-height:55vh}table{border-spacing:0;width:100%;white-space:nowrap;text-align:right;background:white}
td,th{padding:9px 11px;border-bottom:1px solid #e1e9ed}th{background:#e1edef;position:sticky;top:0;z-index:1}tr:hover{background:#f4faf9}th:first-child,td:first-child{text-align:left}tr.focus{background:#fff6de}
#map{display:flex;gap:4px;flex-wrap:wrap;margin:14px 0}#map button{border:0;padding:0;height:22px;width:22px;border-radius:4px;font-size:11px}
#map .miss{background:#dfe7eb;color:#44565f}#map .hit{background:#027a66;color:white}#map .wrong{background:#edbf75;color:#583408}#map button:hover,#map button:focus{outline:2px solid #145966}
summary{color:#126960;margin:10px 0}.tag{background:#fae7dd;color:#8c3819;padding:5px 10px;border-radius:4px}
#fact{background:#f0f6f6;padding:8px;overflow-wrap:anywhere}
</style>
<header><div class="flex"><span>ADLoop　/　TSR　/　RC16</span><div><a href="trace.csv" download>逐框记录</a><a href="comparison.csv" download>逐类对照</a><a href="empty.csv" download>空帧诊断</a></div></div>
<h1>奥捷定位与弱类复核</h1>对照基线为 RC15　·　历史回放，非独立验收　·　未发布</header>
<main>
<aside>对比方案<select id="mode"></select><small>原图短边 ≥24 像素　·　IoU ≥0.50　·　变化为百分点</small></aside>
<div id="hero"></div>
<p>橙线为定位门槛。P 按预测框尺寸统计，R 按原标尺寸统计。先全图一对一匹配，两侧命中数可能不同。数值达到门槛也不能替代独立验证。</p>
<h2>93 个有候选的原漏检</h2>
<section><aside id="traceCC"></aside><div id="traceCards" class="grid"></div>
<p id="summary"></p>
<div id="map"></div><small>每格对应一个原漏检目标。绿色表示找回且类别一致，金色表示找回但类别不同，灰色表示仍漏检。类别一致含 Other，单击可看原标与现判。</small>
<p id="fact">选择方格查看明细</p>
<details><summary>展开逐框记录与旧命中损失</summary><div class="sc" id="traceRows"></div></details></section>
<h2>三项弱类与各地语义</h2>
<section><aside>来源<select id="src"></select>方案<select id="alt"></select>地区<select id="cc"></select>范围<select id="band"></select></aside>
<p id="note"></p><div id="weak" class="sc"></div>
<details id="more"><summary>查看全部 36 项与业务合计</summary><input id="search" placeholder="搜索中文或类别代码"><div id="detail" class="sc"></div></details></section>
<h2>无中近景原标的帧</h2><section><p>按上方数据来源及方案显示。含远牌的画面也可能归入本组。有检出仅提示需核对，不能直接视作误报。</p><div id="empties" class="sc"></div></section>
</main>
<script type="application/json" id="data">__DATA__</script>
<script>
const $=id=>document.getElementById(id),d=JSON.parse($('data').textContent),h=d.panels.hold.sets;
const name=k=>d.regions[k]||k,cn=k=>d.cats[k]||d.totals[k]||k||'未定位';
const pct=x=>x==null?'—':x.toFixed(2)+'%',diff=(a,b)=>a==null||b==null?'—':(b>a?'+':'')+(b-a).toFixed(2),clr=x=>x>0?'up':x<0?'down':'';
function tag(el,k,text='',cls=''){const a=document.createElement(k);a.textContent=text;a.className=cls;el.append(a);return a}
function options(id,items,v){const e=$(id);e.replaceChildren();for(const [k,n] of items)e.add(new Option(n,k));e.value=items.some(t=>t[0]===v)?v:items[0][0]}
function table(id,headers,rows){
 const p=$(id);p.replaceChildren();const t=tag(p,'table'),head=tag(tag(t,'thead'),'tr');
 for(const q of headers)tag(head,'th',q);
 const b=tag(t,'tbody');for(const vals of rows){const r=tag(b,'tr');for(const x of vals)tag(r,'td',x??'—')}
}
function card(p,title,v,sub){const a=tag(p,'div');tag(a,'small',title);tag(a,'strong',v);tag(a,'small',sub);return a}
function draw(){
 const m=$('mode').value;$('hero').replaceChildren();
 for(const cc of ['AT','CZ']){
  const a=h.P[cc].combined.DETECT,b=h[m][cc].combined.DETECT;
  const el=tag($('hero'),'article'),head=tag(el,'div','','flex');tag(head,'h3',name(cc)+' · '+cc);
  const ok=b[1]&&b[0]&&100*b[3]>=95*b[1]&&100*b[2]>=90*b[0];
  tag(head,'span',ok?'回放达线':'定位未达线',ok?'up':'tag');
  const g=tag(el,'div','','grid');
  for(const [k,label,x,y,goal]of [[5,'精确率 P',3,1,95],[6,'召回率 R',2,0,90]]){
   const cell=card(g,label+' · 目标 '+goal+'%',pct(b[k]),'RC15　'+pct(a[k])+'　('+a[x]+'/'+a[y]+')');
   const line=tag(cell,'div','','track');tag(line,'b').style.width=(b[k]||0)+'%';tag(line,'i').style.left=goal+'%';
   tag(cell,'em',b[x]+'/'+b[y]+'　变化 '+diff(a[k],b[k]),clr(b[k]-a[k]));
  }
  tag(el,'p','漏检 '+(a[0]-a[2])+' → '+(b[0]-b[2])+'　未匹配预测 '+(a[1]-a[3])+' → '+(b[1]-b[3]));
 }
 traces()
}
let current='all';
function traces(){
 const m=$('mode').value,ref=d.trace.filter(t=>current==='all'||t[0]===current);
 const missed=ref.filter(t=>!t[5]&&t[4]!=null),got=missed.filter(t=>t[6][m]),same=got.filter(t=>t[3]===t[6][m]);
 const lost=ref.filter(t=>t[5]&&!t[6][m]),extra=ref.filter(t=>!t[5]&&t[4]==null&&t[6][m]);
 const zone=$('traceCards');zone.replaceChildren();
 card(zone,'原漏检找回',got.length+' / '+missed.length,'仅计原有候选的目标');
 card(zone,'其中类别一致',same.length+' / '+got.length,'其中业务类 '+same.filter(t=>t[3]!=='Other'&&t[3]!=='Hard_recog').length);
 card(zone,'新增定位损失',lost.length,'RC15 已定位，当前未定位');
 card(zone,'全部定位净增',got.length+extra.length-lost.length,'含无原候选找回 '+extra.length);
 $('summary').textContent=name(current)+'　·　仍漏检 '+(missed.length-got.length)+' 个有候选目标';
 const coords=t=>t[7].map(x=>x.toFixed(1)).join(', '),map=$('map');map.replaceChildren();$('fact').textContent='选择方格查看明细';
 const desc=t=>[t[0],t[1].slice(0,12)+'…',t[2],coords(t),cn(t[3]),cn(t[6][m]),t[6][m]?(t[3]===t[6][m]?'一致':'错类'):'未定位'];
 missed.forEach((t,i)=>{const v=t[6][m],button=tag(map,'button',i+1,!v?'miss':v===t[3]?'hit':'wrong');
 button.title=desc(t).join(' · ');button.onclick=()=>{$('fact').textContent='#'+(i+1)+' · '+button.title}});
 table('traceRows',['来源','国家','摘要','原标序号','原框 xyxy','原标','候选','状态'],[...missed.map((t,i)=>[i+1,...desc(t)]),...extra.map(t=>['其他新增',...desc(t)]),...lost.map(t=>['原命中损失',...desc(t)])]);
 for(const b of $('traceCC').children)b.className=b.value===current?'on':''
}
function panel(){
 const p=d.panels[$('src').value],keys=Object.keys(p.sets).filter(k=>k!=='P');
 options('alt',(keys.length?keys:['P']).map(k=>[k,d.modes[k]]),$('mode').value);
 regions()
}
function regions(){
 const p=d.panels[$('src').value],q=p.sets[$('alt').value];
 options('cc',Object.keys(q).map(k=>[k,name(k)]),$('cc').value||'all');
 options('band',Object.entries(d.bands).filter(([k])=>q[$('cc').value][k]),$('band').value||'combined');
 details()
}
function details(){
 const p=d.panels[$('src').value],m=$('alt').value,c=$('cc').value,k=$('band').value,q=p.sets[m],a=p.sets.P[c][k],b=q[c][k];
 const pair=(x,i)=>!x?'未测':pct(x[i])+' ('+x[i===5?3:2]+'/'+x[i===5?1:0]+')';
 const row=code=>{const u=a[code],v=b[code];return [cn(code),v?(v[0]?'有原标':'无原标'):'未测',pair(u,5),pair(v,5),diff(u?.[5],v?.[5]),pair(u,6),pair(v,6),diff(u?.[6],v?.[6])]};
 const headers=['项目','状态','RC15 P','候选 P','ΔP','RC15 R','候选 R','ΔR'];
 $('note').textContent=p.note+(m!==$('mode').value?' 本来源不含首屏所选方案或已单独切换，以此处方案为准。':'');
 table('weak',headers,(p.only?['DETECT']:['DETECT','BUSINESS','RARE',...d.rare]).map(row));
 $('more').hidden=p.only;
 if(!p.only){const s=$('search').value.trim().toLowerCase();table('detail',headers,[...Object.keys(d.totals),...Object.keys(d.cats)].filter(k=>(k+cn(k)).toLowerCase().includes(s)).map(row))}
 const all=Object.keys(q).map(cc=>{const x=p.sets.P[cc].frames,y=q[cc].frames;return [name(cc),y?.[0],y?.[1],x?.[2],pct(x?.[3]),y?.[2],pct(y?.[3]),diff(x?.[3],y?.[3])]});
 table('empties',['地区','总帧数','无中近景帧','RC15 检出帧','RC15 检出率','候选检出帧','候选检出率','Δ'],all)
}
for(const cc of ['all','AT','CZ']){const b=tag($('traceCC'),'button',name(cc));b.value=cc;b.onclick=()=>{current=cc;traces()}}
options('mode',Object.keys(h).filter(k=>k!=='P').map(k=>[k,d.modes[k]]),'candidate');
options('src',Object.entries(d.panels).map(([k,p])=>[k,p.title]),'site');
$('mode').onchange=()=>{draw();panel()};
$('src').onchange=panel;$('alt').onchange=regions;
$('cc').onchange=$('band').onchange=$('search').oninput=details;
draw();panel()
</script></html>"""


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('trace', type=Path)
    parser.add_argument('dest', type=Path)
    args=parser.parse_args()
    print(build(args.report,args.trace,args.dest))
