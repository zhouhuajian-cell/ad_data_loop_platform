"""Build a portable local RC15 report from aggregate counts, without fetching resources."""
import argparse
import csv
import io
import json
import math
import os
from pathlib import Path

BANDS = {'combined':'中近景 ≥24 px','medium':'中景 24–47 px','near':'近景 ≥48 px','all':'全尺寸'}
TOTALS = {'DETECT':'标牌定位','BUSINESS':'34 个业务类','WARN':'六类警告牌','RARE':'三项弱类'}
RARE = ['E_SIGN_PEDESTRIAN_ZONE_END','E_SIGN_BICYCLE_STREET_END','E_SIGN_CITY_LIMIT']
KEYS = ('gt','pred','tp_gt','tp_pred','located')
COUNTS = ('frames','empty24','empty24_hit')
REGIONS = {'AT':'奥地利','CZ':'捷克','AT2':'奥地利 · 补充','CZ2':'捷克 · 补充',
           'all':'全部地区','BR':'巴西','DE':'德国','RO':'罗马尼亚','NL':'荷兰','SE':'瑞典',
           'BE':'比利时','CH':'瑞士','RU':'俄罗斯','SK':'斯洛伐克','TH':'泰国','ID':'印度尼西亚'}


def integer(x):
    if type(x) is not int or x < 0:
        raise ValueError('expected non-negative integer counts')
    return x


def rate(a, b):
    return a * 100 / b if b else None


def delta(x, y):
    return None if x is None or y is None else x-y


def stats(row):
    if not row or row.get('gt') is None:
        return None
    gt, pred, tg, tp = [integer(row[k]) for k in KEYS[:-1]]
    loc = row.get('located')
    if tg > gt or tp > pred or (loc is not None and not tg <= integer(loc) <= gt):
        raise ValueError('invalid hit count')
    return [gt, pred, tg, tp, loc, rate(tp, pred), rate(tg, gt)]


def frame_counts(items, cc):
    subset = [v for k,v in items.items() if k != 'all'] if cc == 'all' else [items.get(cc)]
    if not subset and 'all' in items:
        subset = [items['all']]
    if not subset or any(v is None or v.get('frames') is None for v in subset):
        return None
    values = [sum(integer(v[k]) for v in subset) if all(v.get(k) is not None for v in subset)
              else None for k in COUNTS]
    n, empty, hit = values
    if empty is None or hit is None:
        return [n,None,None,None]
    if hit > empty or empty > n:
        raise ValueError('inconsistent frame counts')
    return [n,empty,hit,rate(hit,empty)]


def esc(value):
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'"+value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError('non-finite metric')
        return round(value, 6)
    return value


def output_path(folder):
    dest = Path(folder).absolute()
    if dest.is_symlink() or dest.resolve() != dest:
        raise ValueError('output must not traverse a link')
    if os.name == 'nt':
        import ctypes
        if (not dest.drive or dest.drive.startswith('\\') or
                ctypes.windll.kernel32.GetDriveTypeW(dest.anchor) != 3):
            raise ValueError('use a local fixed drive')
    if dest.exists():
        raise FileExistsError(dest)
    return dest


def build(src, folder):
    dest = output_path(folder)
    raw = json.loads(Path(src).read_bytes())
    cats = {v['code']:v['cn_name'] for v in raw['taxonomy']}
    if len(cats) != 36 or len(raw['taxonomy']) != 36 or 'Hard_recog' not in cats or 'Other' not in cats:
        raise ValueError('expected 36 unique entries')
    details = io.StringIO(newline='')
    frames = io.StringIO(newline='')
    table, empty = csv.writer(details), csv.writer(frames)
    ident = ['来源代码','来源','区域','方案代码','方案']
    fields = ['应检','预测','正确找回','正确预测','定位命中','P(%)','R(%)']
    table.writerow(ident+['尺寸','代码','项目','状态']+['M '+x for x in fields]+fields+['ΔP(百分点)','ΔR(百分点)'])
    keys = ['帧数','无中近景参考帧','其中有检出帧','检出率(%)']
    empty.writerow(ident+['M '+x for x in keys]+keys+['Δ检出率(百分点)'])
    bundle = dict(cats=cats,rare=RARE,regions=REGIONS,bands=BANDS,modes=raw['modes'],panels={})
    for source,panel in raw['panels'].items():
        modes = panel['data']
        if not modes:
            continue
        groups = {'DETECT':TOTALS['DETECT']} if source=='road' else {**TOTALS,**cats}
        packed = dict(title=panel.get('title', source),note=panel.get('note',''),data={},counts={})
        bundle['panels'][source] = packed
        for mode,places in modes.items():
            label = raw['modes'].get(mode, mode)
            packed['data'][mode] = {}
            packed['counts'][mode] = {}
            for cc,ranges in places.items():
                addr = [source,packed['title'],cc,mode,label]
                stat = frame_counts(panel.get('counts',{}).get(mode,{}), cc)
                base = frame_counts(panel.get('counts',{}).get('M',{}), cc)
                packed['counts'][mode][cc] = stat
                empty.writerow(map(esc,addr+(base or [None]*4)+(stat or [None]*4)+
                                   [delta(stat[3],base[3]) if stat and base else None]))
                block = packed['data'][mode][cc] = {}
                for b,band_label in BANDS.items():
                    if b not in ranges:
                        continue
                    cells = block[b] = {}
                    old = modes.get('M',{}).get(cc,{}).get(b,{})
                    for code,name in groups.items():
                        x = None if code=='Hard_recog' else stats(old.get(code))
                        y = None if code=='Hard_recog' else stats(ranges[b].get(code))
                        if x and y and x[0]!=y[0]:
                            raise ValueError(f'reference drift in {source}/{mode}/{cc}/{b}/{code}')
                        cells[code] = y
                        state = ('未测' if not y else '无原标' if not y[0] else
                                 '无预测' if not y[1] else '已测')
                        diffs = [delta(y[i],x[i]) if x and y else None for i in (5,6)]
                        table.writerow(map(esc,addr+[band_label,code,name,state]+
                                           (x or [None]*7)+(y or [None]*7)+diffs))
    if not bundle['panels']:
        raise ValueError('empty result')
    body = json.dumps(bundle,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    dest.mkdir(parents=True,exist_ok=False)
    for filename,content,encoding in [('index.html',PAGE.replace('__BUNDLE__',body),'utf-8'),
                                      ('comparison.csv',details.getvalue(),'utf-8-sig'),
                                      ('empty.csv',frames.getvalue(),'utf-8-sig')]:
        with (dest/filename).open('x',encoding=encoding,newline='') as f:
            f.write(content)
    return dest/'index.html'


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:">
<title>RC15 · 奥捷实测与逐类对照</title>
<style>
*{box-sizing:border-box}body{--ink:#173348;--mid:#526876;--a:#006c63;--rule:#dfE8ea;margin:0;color:var(--ink);background:#f1f5f6;font:14px/1.6 "Segoe UI","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main,header>div{max-width:1400px;margin:auto;padding:0 clamp(14px,3vw,46px)}
header{background:linear-gradient(116deg,#122e46,#0e444b);color:white;padding:21px 0 25px}header>div,.row{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
h1{font-size:clamp(22px,2.5vw,32px);line-height:1.4;margin:5px 0;font-weight:650}h2{font-size:19px;margin:0}h3{font-size:16px;margin:0 0 6px}
header p,small{font-size:12px;margin:0}header p{letter-spacing:1.5px;color:#a1e7d4}header a{display:inline-block;text-decoration:none;padding:7px 13px;border:1px solid #90bcb9;border-radius:7px;color:white;margin:3px}header a:hover{background:#17605f}
nav,.filters{display:flex;flex-wrap:wrap;gap:9px;align-items:end}nav{margin:19px 0 10px}label{color:var(--mid);font-size:12px}input,select,button{background:white;color:var(--ink);font-family:inherit;font-size:14px;min-height:38px;border:1px solid #bed1d6;border-radius:7px;padding:7px 10px;max-width:100%}select,input{display:block;margin-top:4px}button,select,summary{cursor:pointer}button:hover,button.active{border-color:var(--a);color:var(--a);background:#e8f8f3}button.active{box-shadow:inset 0 0 0 1px var(--a);font-weight:650}
nav label{min-width:185px;flex:1}nav select{width:100%}#note{border-left:3px solid #4e98a5;padding:4px 12px;color:#355569;margin:12px 0 20px;line-height:1.65;background:#e7eff2}
.sub,small{color:var(--mid)}.sub{font-size:13px}#focus{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(465px,100%),1fr));gap:14px;margin:11px 0 17px}
article,section,details{background:white;border:1px solid var(--rule);border-radius:12px;overflow:hidden;margin-bottom:14px}
article{position:relative;margin:0;box-shadow:0 3px 12px #0c365608;padding:15px 18px 12px}article h3{font-size:19px}article button{min-height:31px;font-size:13px;padding:4px 12px}
.grid{display:grid;grid-template-columns:0.84fr 1fr 1fr;column-gap:12px;align-items:center;border-top:1px solid var(--rule);padding:10px 0}
.grid h3{font-size:15px}.grid strong{font-size:clamp(19px,2.1vw,26px);font-weight:630;letter-spacing:-.7px;display:block;line-height:1.45}
.grid small{display:block}.pill{padding:2px 7px;font-size:11px;border-radius:5px;background:#e1f5ed;color:var(--a);display:inline-block}
.warn{background:#fff2db;color:#8c500a}.muted{color:#627885;background:#eef4f5}.pos{color:#06775c}.neg{color:#a83c24}
section>.row,.inside,summary{padding:14px 18px}summary{font-size:16px;font-weight:650}summary:hover{background:#eef8f7}
.scroll{overflow:auto;max-height:62vh}table{border-spacing:0;width:100%;text-align:right;white-space:nowrap;font-size:13px}th,td{border-bottom:1px solid var(--rule);padding:9px 12px}th{position:sticky;top:0;background:#213f52;color:#fff;z-index:2;font-weight:500}tr{background:white}tr:hover{background:#edf7f6}
td:first-child,th:first-child{text-align:left;position:sticky;left:0}td:first-child{background:inherit;z-index:1}th:first-child{z-index:3}
td small{display:block;font-size:11px}td b{font-size:15px}.target{background:#fffaed}.target td:first-child{border-left:3px solid #d4a647}.hit{background:#f3f8f9;font-weight:650}
#legend{color:var(--mid);padding:7px 18px 13px;font-size:12px}.filters{padding:0 18px 12px}.filters input{max-width:205px}#foot{padding:0 18px 15px;display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr))}
#foot div{padding:14px;border-radius:9px;background:#f3f7f9}a{color:#026762}p{margin:7px 0}footer{padding:8px 0 32px;color:var(--mid);font-size:12px}
@media(max-width:560px){article{padding:12px}.grid{column-gap:5px;grid-template-columns:.75fr 1fr 1fr}.grid small{font-size:11px}#focus{gap:10px}th,td{padding:7px}td:first-child{max-width:140px;white-space:normal}nav label{min-width:145px}}
</style></head><body>
<header><div><div><p>ADLOOP　 /　TSR　 /　RC15</p><h1>奥捷实测与逐类对照</h1><span>离线实验 · 基线 RC10M + SignNet · 奥捷未达标，未发布</span></div>
<div><a download href="comparison.csv">逐类对照 CSV ↓</a><a download href="empty.csv">空帧诊断 CSV ↓</a></div></div></header>
<main>
<nav><label>数据来源<select id="panel"></select></label><label>对比方案<select id="mode"></select></label><label>原图短边<select id="band"></select></label><label>逐类地区<select id="country"></select></label></nav>
<div id="note"></div>
<div class="row"><h2 id="overview">分国对照</h2><span class="sub" id="scope"></span></div>
<div id="focus"></div>
<details id="countries"><summary>查看全部地区与合计</summary><div class="scroll"><table><thead id="allHead"></thead><tbody id="allBody"></tbody></table></div></details>
<section id="semantic"><div class="row"><h2 id="tableTitle"></h2><span id="total" class="sub"></span></div>
<div class="filters"><label>类别筛选<select id="filter"><option value="all">全部 36 项</option><option value="rare">三项弱类</option><option value="warning">六类警告牌</option><option value="lost">P 或 R 下降</option><option value="zero">有原标零命中</option><option value="missing">未测或无原标</option></select></label>
<label>搜索<input type="search" id="query" placeholder="中文名或代码"></label>
<label>排序<select id="sort"><option value="normal">需求表顺序</option><option value="gt">应检数最多</option><option value="lost">漏定位最多</option><option value="wrong">错类最多</option><option value="dp">精度降幅最大</option><option value="dr">召回降幅最大</option></select></label>
<button type="button" id="clear">重置筛选</button></div>
<div class="scroll"><table><thead><tr><th>牌义</th><th>基线 P</th><th>候选 P</th><th>ΔP</th><th>基线 R</th><th>候选 R</th><th>ΔR</th><th>漏定位</th><th>已定位错类</th></tr></thead><tbody id="classes"></tbody></table></div>
<div id="legend">金色为三项弱类。每个比率下方列出分子和分母，变化量为百分点。漏定位与错类取当前方案，未测、无原标和零命中分别标示。</div></section>
<section><div class="row"><h2>无中近景参考帧诊断</h2><span class="sub">固定按短边 ≥24 px，独立于尺寸切换</span></div>
<div class="scroll"><table><thead><tr><th>地区</th><th>总帧数</th><th>无中近景参考</th><th>基线有检出</th><th>候选有检出</th><th>变化</th></tr></thead><tbody id="empty"></tbody></table></div>
<div class="inside sub">此类帧可能含远小牌。比率为其中出现中近景检出的帧数占比，不能直接视为纯负帧误报率。合计由各地区的分子、分母分别累加。</div></section>
<details open><summary>来源、训练贡献与限制</summary><div id="foot"><div><h3>弱类实采训练</h3>84 帧来自 18 个训练事件，行人区结束 44 帧、非机动车街道结束 31 帧、城市起点 9 帧。帧数体现投入，净收益需看同样本消融对照。</div>
<div><h3>外部辅助素材</h3>Panoramax 共 298 张，比利时 205、瑞士 21、荷兰 72（行人解除 14、非机动车解除 80、城市起点 204），许可 CC BY-SA 4.0。单列来源，不能计入奥捷独立实采验证。</div>
<div><h3>计算口径</h3>按全帧 IoU ≥ 0.50 一对一匹配。P 按预测框尺寸，R 按参考框尺寸，命中数可不同。零分母显示横线。Other 独立列出，Hard_recog 无独立真值，始终不评分。</div>
<div><h3>发布边界</h3>奥地利、捷克分别检查中近景定位 P ≥ 95%、R ≥ 90%。每项用原始计数比较。语义、真实来源、空帧及回退仍须单独验证，合计不代替分国。</div></div></details>
<footer>ADLoop · 离线对照报告　/　切换来源时仅提供该来源已有的方案。</footer></main>
<script id="data" type="application/json">__BUNDLE__</script>
<script>
const $=id=>document.getElementById(id), D=JSON.parse($('data').textContent);
function n(parent,tag,text='',cls=''){const e=document.createElement(tag);e.textContent=text;e.className=cls;parent.append(e);return e}
function select(id,list,pref){const e=$(id);e.replaceChildren();for(const [key,label] of list)e.add(new Option(label,key));e.value=list.some(([k])=>k===pref)?pref:list[0]?.[0]||''}
function fmt(x){return x==null?'—':x.toFixed(2)+'%'}
function diff(a,b){return a==null||b==null?null:b-a}
function delta(a,b,k){return diff(a?.[k],b?.[k])}
function signed(x){return x==null?'—':(x>0?'+':'')+x.toFixed(2)}
function color(x){return x==null||!x?'':x>0?'pos':'neg'}
function region(k){return D.regions[k]||k}
function panel(){return D.panels[$('panel').value]}
function model(){return $('mode').value}
function cc(){return $('country').value}
function band(){return $('band').value}
function cells(m,c){return panel().data[m]?.[c]?.[band()]||{}}
function count(m,c){return panel().counts[m]?.[c]}
function road(){return $('panel').value==='road'}
function order(){return Object.keys(panel().data[model()]).sort((a,b)=>priority(a)-priority(b))}
function priority(k){return ({AT:0,CZ:1,AT2:2,CZ2:3,all:99})[k]??10}
function chooseMode(){
 const c=order();select('country',c.map(k=>[k,region(k)]),cc()||'AT');
 const bands=Object.entries(D.bands).filter(([k])=>c.some(x=>panel().data[model()][x][k]));
 select('band',bands,band()||'combined');render()
}
function choosePanel(){
 const p=panel(),modes=Object.keys(p.data);
 const list=modes.length>1?modes.filter(m=>m!=='M'):modes;
 select('mode',list.map(m=>[m,D.modes[m]||m]),modes.includes(model())&&model()!=='M'?model():'candidate');
 chooseMode()
}
function ratio(parent,v,k,tag='td'){
 const cell=n(parent,tag);
 n(cell,'b',v?fmt(v[k]):'未测');
 if(v)n(cell,'small',k===5?v[3]+' / '+v[1]:v[2]+' / '+v[0]);
 return cell
}
function change(row,x){n(row,'td',signed(x),color(x))}
function jump(parent,c){
 const b=n(parent,'button',c===cc()?'已选地区':'查看明细',c===cc()?'active':'');
 b.onclick=()=>{$('country').value=c;render();$(road()?'empty':'semantic').scrollIntoView({block:'nearest'})}
}
function card(c){
 const a=cells('M',c),b=cells(model(),c),f=count(model(),c),box=n($('focus'),'article');
 const line=n(box,'div','','row'),title=n(line,'div');n(title,'h3',region(c)+'  ·  '+c);
 n(title,'small',f?f[0]+' 帧':'帧数未提供');jump(line,c);
 for(const k of road()?['DETECT']:['DETECT','BUSINESS']){
    let u=a[k],v=b[k],g=n(box,'div','','grid'),label=n(g,'div');
    n(label,'h3',k==='DETECT'?'标牌定位':'业务语义');
    if(k==='DETECT'&&['AT','CZ'].includes(c)&&$('panel').value==='hold'&&band()==='combined'){
       const known=v&&v[0]>0&&v[1]>0,ok=known&&100*v[3]>=95*v[1]&&100*v[2]>=90*v[0];
       n(label,'span',!known?'证据不足':ok?'定位双达标':'定位未达标','pill '+(!known?'muted':ok?'':'warn'))
    } else n(label,'small',k==='DETECT'?'仅核对位置':'位置与类别');
    for(const i of [5,6]){
      const col=n(g,'div'),d=delta(u,v,i);
      n(col,'small',i===5?'精确率 P':'召回率 R');n(col,'strong',v?fmt(v[i]):'未测');
      if(v)n(col,'small',i===5?v[3]+' / '+v[1]:v[2]+' / '+v[0]);
      n(col,'small','基线 '+(u?fmt(u[i]):'未测')+(u?' · '+(i===5?u[3]+' / '+u[1]:u[2]+' / '+u[0]):''));n(col,'span',d==null?'—':signed(d)+' 个百分点',color(d))
    }
 }
}
function summary(countries){
 const head=$('allHead'),body=$('allBody'),emp=$('empty');head.replaceChildren();body.replaceChildren();emp.replaceChildren();
 const h=n(head,'tr');n(h,'th','地区');
 const subsets=road()?[['DETECT','定位']]:[['DETECT','定位'],['BUSINESS','业务'],['WARN','警告牌'],['RARE','弱类']];
 for(const [,title] of subsets)for(const key of ['P','R'])n(h,'th',title+' '+key);
 for(const c of countries){
   const t=n(body,'tr','',c===cc()?'hit':''),h=n(t,'td'),a=cells('M',c),b=cells(model(),c);
   const btn=n(h,'button',region(c));btn.onclick=()=>{$('country').value=c;render()};
   for(const [k] of subsets)for(const i of [5,6]){
      const cell=ratio(t,b[k],i),d=delta(a[k],b[k],i);
      n(cell,'small','基线 '+fmt(a[k]?.[i])+'  '+signed(d),color(d))
   }
   const e=n(emp,'tr','',c===cc()?'hit':''),u=count('M',c),v=count(model(),c);
   n(e,'td',region(c));n(e,'td',v?.[0]??'—');n(e,'td',v?.[1]??'—');
   for(const z of [u,v]){
      const cell=n(e,'td',z?fmt(z[3]):'未测');
      if(z?.[1]!=null)n(cell,'small',z[2]+' / '+z[1])
   }
   const d=delta(u,v,3);n(e,'td',signed(d),color(-d))
 }
}
function details(){
 $('semantic').hidden=road(); if(road())return;
 const body=$('classes'),a=cells('M',cc()),b=cells(model(),cc());body.replaceChildren();
 const query=$('query').value.toLowerCase().trim(),filter=$('filter').value;
 const list=[];
 for(const [k,title] of Object.entries(D.cats)){
  const x=a[k],y=b[k],p=delta(x,y,5),r=delta(x,y,6),rare=D.rare.includes(k);
  if(!({all:true,rare,warning:/^warning/i.test(k),zero:y?.[0]>0&&y[2]===0,missing:!y?.[0],lost:p<0||r<0})[filter])continue;
  if(!(k+title).toLowerCase().includes(query))continue;
  const lost=y?.[4]!=null?y[0]-y[4]:null,wrong=y?.[4]!=null?y[4]-y[2]:null;
  const rank=({normal:0,gt:y?.[0],lost,wrong,dp:p==null?null:-p,dr:r==null?null:-r})[$('sort').value]??-Infinity;
  list.push({k,title,x,y,p,r,rare,lost,wrong,rank})
 }
 for(const {k,title,x,y,p,r,rare,lost,wrong} of list.sort((a,b)=>b.rank-a.rank)){
   const t=n(body,'tr','',rare?'target':''),key=n(t,'td',title);key.title=k;
   if(!y||!y[0]||!y[2])n(key,'small',!y?'未测':!y[0]?'无原标':'有原标零命中');
   for(const i of [5,6]){ratio(t,x,i);ratio(t,y,i);change(t,i===5?p:r)}
   n(t,'td',lost??'—');n(t,'td',wrong??'—')
 }
 $('tableTitle').textContent=region(cc())+' · 逐类语义';
 $('total').textContent=list.length+' / 36 项　·　基线 RC10M';
 if(!list.length)n(n(body,'tr'),'td','没有符合筛选条件的类别').colSpan=9
}
function render(){
 const countries=order(),pair=countries.includes('AT')&&countries.includes('CZ');
 $('focus').replaceChildren();
 let chosen=pair&&['AT','CZ'].includes(cc())?['AT','CZ']:[cc()];
 for(const c of chosen)card(c);
 $('overview').textContent=road()?'AI 参考 · 仅定位诊断':'分国对照';
 $('scope').textContent=D.bands[band()]+'　·　'+(D.modes[model()]||model());
 $('note').textContent=(road()?'道路盲抽仅作诊断，时间段隔离不能证明路线独立。AT2 和 CZ2 为另一个传感器来源。 ':'')+(panel().note||'');
 $('note').hidden=!$('note').textContent;
 summary(countries);details()
}
$('panel').onchange=choosePanel;$('mode').onchange=chooseMode;
for(const id of ['country','band'])$(id).onchange=render;
for(const id of ['sort','filter'])$(id).onchange=details;
$('query').oninput=details;
$('clear').onclick=()=>{$('query').value='';$('filter').value='all';$('sort').value='normal';details()};
select('panel',Object.entries(D.panels).map(([k,v])=>[k,v.title]),'hold');choosePanel();
</script></body></html>"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src',type=Path)
    parser.add_argument('folder',type=Path)
    args = parser.parse_args()
    print(build(args.src,args.folder))
