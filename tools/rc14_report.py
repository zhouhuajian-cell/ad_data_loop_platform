"""Local static SignNet joint evaluation report. No remote dependencies."""
import argparse
import csv
import json
import os
from pathlib import Path

BANDS = dict(combined='中近景', medium='中景', near='近景', all='全距离')
KEYS = ('gt', 'pred', 'tp_gt', 'tp_pred', 'located')
TOTAL = dict(code='BUSINESS', cn_name='业务类合计')


def metrics(v):
    if v is None or v.get('gt') is None:
        return None
    gt, pred, tg, tp, loc = (v[k] for k in KEYS)
    if not (all(type(v[k]) is int for k in KEYS) and
            0 <= tg <= loc <= gt and 0 <= tp <= pred):
        raise ValueError('invalid counts')
    return dict(gt=gt, pred=pred, tg=tg, tp=tp, missed=gt-loc, wrong=loc-tg,
                p=100*tp/pred if pred else None, r=100*tg/gt if gt else None)


def safe(x):
    if isinstance(x, str) and x.lstrip().startswith(('=', '+', '-', '@')):
        return "'"+x
    return '' if x is None else x


def build(src, dest):
    if os.name == 'nt':
        import ctypes
        dest = dest.absolute()
        if (not dest.drive or dest.drive.startswith('\\') or dest.resolve()!=dest or
                ctypes.windll.kernel32.GetDriveTypeW(dest.anchor)!=3):
            raise ValueError('use a local fixed disk')
    d = json.loads(src.read_bytes())
    cats = d['taxonomy']
    if len({c['code'] for c in cats}) != 36 or len(cats)!=36 or 'M' not in d['modes']:
        raise ValueError('expected 36 unique classes and a baseline')
    rows = []
    compact = dict(taxonomy=cats, countries=d['countries'], modes=d['modes'], bands=BANDS, data={})
    for mode, title in d['modes'].items():
        for cc in d['countries']:
            for band, label in BANDS.items():
                raw = d['data'].get(mode, {}).get(cc, {}).get(band, {})
                block = {}
                for item in cats+[TOTAL]:
                    k = item['code']
                    v = None if k=='Hard_recog' else metrics(raw.get(k))
                    block[k] = v
                    state = '未测' if v is None else ('无原标' if not v['gt'] else '已测')
                    rows.append([cc, label, mode, title, k, item['cn_name'], state]+[
                        (v or {}).get(f) for f in ('gt','pred','tp','tg','missed','wrong','p','r')])
                compact['data']['/'.join([mode,cc,band])] = block
                if 'WARN' in raw:
                    block['WARN']=metrics(raw['WARN'])
    payload = json.dumps(compact, ensure_ascii=False, allow_nan=False, separators=(',',':')).replace('<',r'\u003c')
    dest.mkdir(parents=True)
    with (dest/'classes.csv').open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['国家','范围','实验','方案','代码','牌义','状态','原标','预测','正确预测','正确找回',
                         '漏定位','已定位错类','P (%)','R (%)'])
        writer.writerows(map(safe, row) for row in rows)
    (dest/'index.html').write_text(HTML.replace('__DATA__',payload), encoding='utf-8')
    if 'P' in d['modes']:
        with (dest/'comparison.csv').open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(['国家','代码','牌义','状态','中近景原标','RC10M P%','RC10M R%','RC13原分类 P%','RC13原分类 R%',
                        '推荐 P%','推荐 R%','精度变化(百分点)','召回变化(百分点)','原漏定位','候选漏定位','原错类','候选错类'])
            for cc in d['countries']:
                for t in cats:
                    code=t['code']
                    a,j,b=[compact['data'][m+'/'+cc+'/combined'][code] for m in ('M','J','P')]
                    def rate(x,key):
                        return None if not x or x[key] is None else round(x[key],4)
                    def change(key):
                        return None if not a or not b or None in (a[key],b[key]) else round(b[key]-a[key],4)
                    w.writerow([safe(cc),safe(code),safe(t['cn_name']),'未测' if not b else '无原标' if not b['gt'] else '已测',
                                b['gt'] if b else None]+[rate(x,k) for x in (a,j,b) for k in ['p','r']]+
                               [change('p'),change('r')]+[rate(x,k) for k in ['missed','wrong'] for x in [a,b]])
    print('CSV', len(rows), 'rows including business totals')


HTML = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>交通牌 · 联合评估</title>
<style>
*{box-sizing:border-box}body{margin:auto;width:min(1240px,96vw);background:#f0f4f7;color:#183245;font:15px/1.6 system-ui;font-variant-numeric:tabular-nums;padding:24px 0}
header{background:#102f42;color:white;padding:22px 26px;border-radius:15px}h1{font-size:26px;margin:8px 0}
a{float:right;color:#a7f6dd}main{display:flex;gap:14px;flex-wrap:wrap;margin:18px 0;align-items:end}
select,input{display:block;font:inherit;margin-top:3px;padding:8px 10px;border:1px solid #c5d4dc;border-radius:6px;background:white;max-width:90vw;color:inherit}
aside{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
article{background:white;border-radius:10px;padding:12px 17px}strong{display:block;font-size:24px}
section{overflow:auto;border-radius:12px;max-height:72vh}table{background:white;text-align:right;border-collapse:separate;border-spacing:0;width:100%;white-space:nowrap}
td,th{padding:10px;border-bottom:1px solid #e3eaee}th{position:sticky;top:0;background:#193f52;color:white;z-index:1}
td:first-child,th:first-child{position:sticky;left:0;text-align:left}td:first-child{background:inherit}th:first-child{z-index:2}
tr{background:white}tr:hover{background:#eaf6fc}tr.warn{background:#fff8e7}tr.warn td:first-child{border-left:4px solid #eba636}
.up{color:#007560}.down{color:#b5331a}small,p{color:#4c6674}p{margin:10px 0}
</style>
<header><a href="classes.csv" download>下载全部 CSV ↓</a>ADLoop　/　TSR　·　离线研究
<h1>交通牌定位与语义联合评估</h1>历史有牌图像 6,666 帧 · 36 项逐类对照 · 已用于分析，非独立盲测</header>
<p>三角牌按三顶点外接框重新计分，两组使用相同原标。仅奥地利和捷克换用 RC13 检测。警告分歧方案只在新旧分类涉及警告牌时切换，低于阈值归入 Other 暂存。结果仅供离线评估。</p>
<main>
<label>候选方案<select id="mode"></select></label><label>国家<select id="cc"></select></label>
<label>原图尺寸<select id="band"></select></label><label>显示<select id="filter"><option>全部类别</option><option>警告牌</option><option>召回下降</option><option>精确率下降</option><option>有原标零命中</option></select></label>
<label>排序<select id="sort"><option>需求表顺序</option><option>漏定位最多</option><option>错类最多</option><option>召回提升最多</option><option>精度下降最多</option><option>原标最多</option></select></label>
<label>查找牌义<input id="search" type="search" placeholder="中文或类别代码"></label></main>
<aside id="cards"></aside>
<p id="warnline"></p>
<details><summary>展开各国对比 · 点击国家查看 36 项</summary>
<section><table><thead><tr><th>地区</th><th>原 P</th><th>原 R</th><th>候选 P</th><th>候选 R</th><th>警告牌 P</th><th>警告牌 R</th><th>警告牌原标</th></tr></thead>
<tbody id="country"></tbody></table></section></details>
<p id="caption"></p>
<section><table><thead><tr><th>牌义</th><th>原标</th><th>预测</th><th>原 P</th><th>候选 P</th><th>ΔP</th><th>原 R</th><th>候选 R</th><th>ΔR</th><th>漏定位</th><th>错类</th></tr></thead><tbody id="rows"></tbody></table></section>
<p>上方汇总始终覆盖 34 个业务类。琥珀色标记警告牌。表中计数为候选方案，错类只统计已定位目标。变化单位为百分点。</p>
<p>IoU ≥ 0.50 一对一匹配。精确率 P 按预测框短边分组，召回率 R 按原标框短边分组。中景 24–47 像素，近景 ≥48 像素。尺寸是距离代理。</p>
<p>未测表示缺评估记录，横线表示分母为零或缺对照。Other 单列，Hard_recog 缺独立真值。单一历史集无法证明部署收益。</p>
<script type="application/json" id="payload">__DATA__</script>
<script>
const el=id=>document.getElementById(id), D=JSON.parse(el('payload').textContent);
const names={all:'全部已测国家',AT:'奥地利',CZ:'捷克',DE:'德国',BR:'巴西',RU:'俄罗斯',SK:'斯洛伐克',TH:'泰国',RO:'罗马尼亚',ID:'印度尼西亚'};
function options(id,list){for(const [k,v] of list) el(id).add(new Option(v,k))}
options('mode',Object.entries(D.modes).filter(([k])=>k!='M'));
options('band',Object.entries(D.bands));options('cc',D.countries.map(k=>[k,names[k]||k]));
if(D.modes.J)el('mode').value=D.modes.P?'P':'J';
const pct=x=>x==null?'—':x.toFixed(2)+'%', diff=(x,y)=>x==null||y==null?null:y-x;
const change=x=>x==null?'—':(x>0?'+':'')+x.toFixed(2);
function node(parent,type,label,style=''){
 const n=document.createElement(type);n.textContent=label;n.className=style;parent.append(n);return n
}
function render(){
 const block=m=>D.data[[m,el('cc').value,el('band').value].join('/')];
 const A=block('M'),B=block(el('mode').value),a=A.BUSINESS,b=B.BUSINESS;
 const cards=el('cards'),body=el('rows');cards.replaceChildren();body.replaceChildren();
 for(const [key,label] of [['p','精确率 P'],['r','召回率 R'],['missed','漏定位'],['wrong','已定位错类']]){
   const f=v=>!v?'未测':key.length===1?pct(v[key]):v[key];
   const card=node(cards,'article',label);node(card,'strong',f(b));node(card,'small','基线　'+f(a))
 }
 const warnLine=el('warnline'),country=el('country');
 const wx=A.WARN,wy=B.WARN;
 warnLine.textContent=wy?'六类警告牌　P '+pct(wx.p)+' → '+pct(wy.p)+'　　R '+pct(wx.r)+' → '+pct(wy.r)+'　　正确找回 '+wy.tg+' / '+wy.gt:'警告牌未测';
 country.replaceChildren();
 for(const cc of D.countries){
  const v=m=>D.data[[m,cc,el('band').value].join('/')],base=v('M').BUSINESS,q=v(el('mode').value),z=q.BUSINESS,w=q.WARN;
  const tr=node(country,'tr','');tr.style.cursor='pointer';
  tr.onclick=()=>{el('cc').value=cc;render()};
  node(tr,'td',names[cc]||cc);
  for(const t of [base,z,w])for(const k of ['p','r'])node(tr,'td',t?pct(t[k]):'未测');
  node(tr,'td',w?w.gt:'未测')
 }
 const query=el('search').value.trim().toLowerCase(), list=[];
 for (const t of D.taxonomy){
   const k=t.code,x=A[k],y=B[k],warn=/^warning/i.test(k)||t.cn_name.startsWith('注意');
   const dp=diff(x?.p,y?.p),dr=diff(x?.r,y?.r);
   if(![true,warn,dr<0,dp<0,y?.gt>0&&y.tg===0][el('filter').selectedIndex]||!(k+t.cn_name).toLowerCase().includes(query))continue;
   const score=[0,y?.missed,y?.wrong,dr,dp==null?null:-dp,y?.gt][el('sort').selectedIndex]??-Infinity;
   list.push({t,x,y,warn,dp,dr,score})
 }
 el('caption').textContent='基线　'+D.modes.M+'　·　显示 '+list.length+' / 36 项'+(b?'':'　·　当前选择未测');
 for(const {t,x,y,warn,dp,dr} of list.sort((a,b)=>b.score-a.score)){
    const tr=node(body,'tr','',warn?'warn':'');
    node(tr,'td',t.cn_name).title=t.code;
    const show=(v,key)=>v?pct(v[key]):'未测';
    [y?.gt,y?.pred,show(x,'p'),show(y,'p'),change(dp),show(x,'r'),show(y,'r'),change(dr),y?.missed,y?.wrong].forEach((v,i)=>{
       const d=i===4?dp:i===7?dr:null;
       node(tr,'td',v??'—',d>0?'up':d<0?'down':'');
    })
 }
}
document.querySelectorAll('select,input').forEach(n=>n.addEventListener('input',render));render()
</script></html>"""


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('summary', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    build(args.summary, args.dest)
