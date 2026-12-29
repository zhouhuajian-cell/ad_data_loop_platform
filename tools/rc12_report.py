"""Self-contained country comparison for the last small-sign trial."""
import json,sys
from pathlib import Path

CODES={'AT':'奥地利','BR':'巴西','CZ':'捷克','DE':'德国','ID':'印度尼西亚','RO':'罗马尼亚','RU':'俄罗斯','SK':'斯洛伐克','TH':'泰国','micro':'九国合计'}
def percent(n):
    return '—' if n is None else f'{n*100:.2f}%'

def delta(a,b):
    if a is None or b is None:return '—'
    value=100*(a-b)
    return f'<span class="{"gain" if value>0 else "loss" if value<0 else ""}">{value:+.2f}</span>'

def report(folder):
    d=json.loads((folder/'summary.json').read_bytes())
    parts=['''<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>小牌训练效果 · ADLoop</title><style>
    body{background:#f2f6f8;color:#193749;font:14px/1.7 system-ui;margin:0;font-variant-numeric:tabular-nums}main{width:min(96%,1280px);margin:22px auto}section,header{background:white;border-radius:14px;padding:20px;margin:15px 0}header{background:#153746;color:white}h1,h2,h3,p{margin:6px 0}h1{font-size:26px}h2{font-size:20px}h3{font-size:15px}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:13px}th,td{text-align:right;border-bottom:1px solid #dbe6ed;padding:8px 11px}th{background:#e9f3f6}tr:last-child{font-weight:600}tr:hover{background:#edf7fa}.scroll{overflow:auto}.gain{color:#007762}.loss{color:#ae3928}header a{color:#a6eadb}small{color:#4c6b7e}button{font:inherit;border:1px solid #aec6cf;border-radius:6px;padding:6px 14px;background:white;cursor:pointer;margin-right:6px}button.on{background:#096457;color:white}.warning{padding:12px;background:#fff5df;color:#86431c}</style>
    <main><header><h1>小目标与真实误检 · 九国实测</h1>
    <p>M 为现网 RC10M。H 加入实拍小牌和真实误报重放。S 与 H 使用相同标注和背景，换入 2,600 张曝光和模糊困难图。</p>
    <a href="九国对照.csv" download>逐国 CSV</a>　<a href="../index.html">查看罗马尼亚 30 张闭环</a>　<a href="../semantic-audit/index.html">查看旧语义基线</a></header>
    <button class="on" onclick="selectPanel(this,0)">九国实采</button><button onclick="selectPanel(this,1)">外部复测</button>''']
    for j,p in enumerate(['native','external']):
        panel=d['panels'][p]
        ref=panel['M']['micro']
        def get(a,c):return panel[a]['micro'] if c=='micro' else panel[a]['countries'][c]
        parts.append('<section'+(' hidden' if j else '')+'><h2>'+('实采参考 · AI 目检，未经人工核准' if not j else '外部数据 · 空帧很少，不能推算现场误报率')+'</h2>')
        parts.append(f"<p>{ref['n']} 张，正例 {ref['positive']} 张，空帧 {ref['empty']} 张。P / R 分别为精确率和召回率。变化按百分点，S 减 H 衡量困难成像的增量。</p>")
        for k,title in [('image','按图挖掘'),('box','按框定位')]:
            parts.append('<h3>'+title+'</h3><div class="scroll"><table><tr><th>国家</th><th>图数</th><th>RC10M P/R</th><th>H P/R</th><th>S P/R</th><th>H−M</th><th>S−M</th><th>S−H</th></tr>')
            for c,name in CODES.items():
                row=[name,str(get('M',c)['n'])]
                for a in 'MHS':
                    row.append(' / '.join(percent(get(a,c)[k][q])for q in 'pr'))
                for a,b in ['HM','SM','SH']:
                    row.append(' / '.join(delta(get(a,c)[k][q],get(b,c)[k][q]) for q in 'pr'))
                parts.append('<tr>'+''.join('<td>'+z+'</td>'for z in row)+'</tr>')
            parts.append('</table></div>')
        parts.append('<h3>小牌召回与误报</h3><div class="scroll"><table><tr><th>国家</th><th>小于24真值框</th><th>小于16召回 M / H / S</th><th>小于24召回 M / H / S</th><th>小于24误框 M / H / S</th><th>全部误框 M / H / S</th></tr>')
        for c,name in CODES.items():
            row=[name,str(get('M',c)['small24']['n'])]
            for k in ['small16','small24']:
                row.append(' / '.join(percent(get(a,c)[k]['r'])for a in 'MHS'))
            for k in ['small24','box']:
                row.append(' / '.join(str(get(a,c)[k]['fp']) for a in 'MHS'))
            parts.append('<tr>'+''.join('<td>'+z+'</td>' for z in row)+'</tr>')
        parts.append('</table></div><p>困难仿真平均变化及 95% 配对抽样区间</p>')
        for i,k in enumerate(('图 P','图 R','框 P','框 R')):
            r=d['intervals'][p]['micro']
            lo,hi=r['ci'][i]
            parts.append(f"<small>{k} {(r['pr'][2][i]-r['pr'][1][i])*100:+.2f}（{lo:+.2f} 至 {hi:+.2f}）　</small>")
        parts.append('</section>')
    parts.append('''<section class="warning">这是单次等预算训练。43 张误检裁图为 AI 复核的弱负例。仿真保留原有牌面与位置，不能证明模型读懂了数字和道路规则。实采按录制组、外部按帧重抽。多个国家样本少，需与明细一起解读。</section></main>
    <script>function selectPanel(b,i){document.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b));document.querySelectorAll("section:not(.warning)").forEach((el,k)=>el.hidden=i!==k)}</script></html>''')
    with (folder/'index.html').open('x',encoding='utf8') as f:f.write(''.join(parts))

if __name__=='__main__': report(Path(sys.argv[1]))
