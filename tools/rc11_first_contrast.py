"""Release the first direct simulation contrast without imputing any unmeasured arms."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from rc11_common import check, digest, save
from rc11_collect import verify
from rc11_report import CC, checked_summary, calc
from rc11_gallery import build
from rc11_effects import points, SEED


def value(row):
    return [row[k][s] for k in ('image','box') for s in ('tp','fp','fn')]


def comparison(by_arm,groups,reps=4000):
    check(set(by_arm)==set('MAC') and set(groups)==set(by_arm['A'])==set(by_arm['C'])==set(by_arm['M']),
          'incomplete native panel')
    rng = np.random.default_rng(SEED)
    results = {}
    first = by_arm['M']
    total = np.zeros((reps,3,6),dtype=np.int64)
    for cc in sorted({x['country'] for x in first.values()}):
        keys = [i for i in first if first[i]['country']==cc]
        gids = sorted({groups[i] for i in keys})
        counts = np.zeros((len(gids),3,6),dtype=np.int64)
        for sid in keys:
            for j,arm in enumerate('MAC'):
                r = by_arm[arm][sid]
                check(r['country']==cc and r['sha']==sid and r['threshold']==first[sid]['threshold'] and
                      r['positive']==first[sid]['positive'],'label alignment')
                counts[gids.index(groups[sid]),j,:] += value(r)
        n = len(gids)
        w = rng.multinomial(n,[1/n]*n,size=reps)
        draw = (w@counts.reshape(n,-1)).reshape(reps,3,6)
        total += draw
        results[cc] = group(by_arm,keys,draw if n>1 else None,n)
    results['micro'] = group(by_arm,list(first),total,len(set(groups.values())))
    return results


def group(by_arm,keys,draw,units):
    rows = np.array([[value(by_arm[a][k]) for k in keys] for a in 'MAC'])
    items = rows.sum(axis=1)
    measured = points(items)
    quantiles = []
    for i in range(4):
        interval = [None,None]
        if draw is not None:
            sampled = points(draw)[:,:,i]
            deltas = 100*(sampled[:,2]-sampled[:,1])
            valid = deltas[np.isfinite(deltas)]
            if len(valid)>=.9*len(deltas):
                interval = np.percentile(valid,[2.5,97.5]).tolist()
        quantiles.append(interval)
    gained = [k for k in keys if by_arm['A'][k]['image']['tp']<by_arm['C'][k]['image']['tp']]
    lost = [k for k in keys if by_arm['A'][k]['image']['tp']>by_arm['C'][k]['image']['tp']]
    return dict(n=len(keys),units=units,counts=items.tolist(),pr=measured.tolist(),ci=quantiles,
                gained=len(gained),lost=len(lost))


def format_percent(x):
    return f'{100*x:.2f}%'


def pp(x):
    return f'{x:+.2f}' if abs(x)>.00001 else '0.00'


def change(value):
    return '<strong class="'+('up' if value>0 else 'down' if value<0 else 'zero')+'">'+pp(value)+'</strong>'


def render(data,titles):
    block = []
    for i,caption in ((0,'图级 · 精准挖掘'),(2,'框级 · 目标定位')):
        block.append('<section><h2>'+caption+'</h2><div class="scroll"><table><thead><tr><th>国家</th><th>图片</th>'
                     '<th>RC10M　P / R</th><th>A　P / R</th><th>C　P / R</th><th>C − RC10M</th>'
                     '<th>C − A</th><th>命中变化</th><th>误检变化</th></tr></thead><tbody>')
        for cc,z in data.items():
            pr = z['pr']
            cells = [titles[cc],str(z['n'])]
            for v in pr:
                cells.append(format_percent(v[i])+' / '+format_percent(v[i+1]))
            for ref in (0,1):
                cells.append(' / '.join(change(100*(pr[2][j]-pr[ref][j])) for j in (i,i+1)))
            for j in (0,1):
                idx = 3*(i//2)+j
                delta = z['counts'][2][idx]-z['counts'][1][idx]
                cells.append(f'{delta:+d}' if delta else '0')
            block.append('<tr class="'+('focus' if cc in ('RO','micro') else '')+'">'+
                         ''.join('<td>'+s+'</td>' for s in cells)+'</tr>')
        block.append('</tbody></table></div></section>')
    head = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RC11 首次仿真对照</title><style>
*{box-sizing:border-box}body{font:14px/1.7 system-ui,"Microsoft YaHei",sans-serif;margin:0;background:#f1f5f6;color:#133545}
main{max-width:1320px;width:96%;margin:20px auto}section,header{padding:20px;border-radius:10px;margin:15px 0;background:white}
header{background:#113446;color:white}h1,h2{margin:0 0 8px}h1{font-size:24px}h2{font-size:18px}
header a{color:#abeae1;margin-right:20px}.scroll{overflow:auto}table{font-size:13px;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}
th,td{text-align:right;padding:8px 11px;border-bottom:1px solid #dfe9ed}th{background:#eaf1f4;color:#395968;font-weight:600}
.focus{background:#eff7fa}th:first-child,td:first-child{text-align:left}.up{color:#06775b}.down{color:#b3442e}.zero{color:#678594}
p{max-width:1150px;margin:7px 0}a{color:#075e8d}</style><main>
<header><h1>首次仿真对照　／　九国实采 572 张</h1>
<p>只展示已测的 RC10M、普通续训 A 和仿真 C。首个训练种子 20261229，固定原国家阈值。未部署。</p>
<a href="gallery.html">查看逐帧得失 ↗</a><a href="逐国变化.csv" download>逐国差值与区间 ↓</a>
<a href="../失真核查/index.html">检查仿真失真 ↗</a></header>
<section><p>每格按精确率 P、召回率 R 的顺序列出。变化按百分点。C 减 A 对比的是同样步数下，换入 1,060 张罗马尼亚仿真图的效果。右两列也按 C 减 A 计算，误检增加表示代价。</p>
<p>两组保留相同原始训练排程，A 增加同尺寸实采目标，C 改为仿真目标。C 与 RC10M 的差值还包括普通续训。实采图与仿真帧没有相同摘要。</p></section>"""
    tail = """<section><h2>读数限制</h2>
<p>这是首次对照，不能替代完整四组实验。C 使用整批 P1 的替换框，只监督已知位置，不把未标区域当背景。615 张有后置语义风险，643 张触发亮度或对比度提示，两类有重叠。结果包含国家、背景和成像条件差异，不能直接解释为渲染真实感的收益。</p>
<p>区间在 CSV 中按国家分层、按采集组配对重抽 4,000 次。只有一个采集组时不报告该国区间。没有计入多次训练波动。罗马尼亚仅 62 张正例，每命中一张影响约 1.61 个召回百分点。</p></section></main></html>"""
    return head+''.join(block)+tail


def publish(private,dest):
    private = private.resolve()
    root = private/'seed20261229'
    check(not dest.exists() and dest.resolve().is_relative_to((private.parent/'platform/数据交付').resolve()),'new project folder')
    parts = {}
    for a in 'MAC':
        folder = root/'native-only'/a if a!='M' else private/'metrics/ref-v2'
        if a!='M':
            verify(root/'evidence'/a,20261229,a,['native'],True)
        summary = checked_summary(folder,['native'])
        predictions = root/'evidence'/a/'predictions' if a!='M' else folder/'predictions'
        check(summary['panels']['native']['predictions_sha256']==digest(predictions/'native.jsonl'),'prediction link')
        records = [row for row in map(json.loads,(folder/'frames.jsonl').read_bytes().splitlines()) if row['panel']=='native']
        parts[a] = {r['sha']:r for r in records}
        check(len(records)==len(parts[a])==572,'native size')
    groups = json.loads((private/'check/split-v2.json').read_bytes())['panel_groups']['native']
    report = comparison(parts,groups)
    labels = dict(CC,micro='九国微平均')
    dest.mkdir(parents=True)
    save(dest/'summary.json',report)
    with (dest/'逐国变化.csv').open('x',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['国家','图片数','采集组数','指标','RC10M%','A%','C%','C−原版(百分点)','C−A(百分点)','C−A区间下限','C−A区间上限'])
        for cc,r in report.items():
            for i,field in enumerate(('图P','图R','框P','框R')):
                m,a,c = [arm[i] for arm in r['pr']]
                writer.writerow([labels[cc],r['n'],r['units'],field,calc(m),calc(a),calc(c),calc(c,m),calc(c,a),*r['ci'][i]])
    (dest/'index.html').write_text(render(report,labels),encoding='utf8')
    build(private,dest/'gallery.html',[(20261229,'native-only')],arms='AC')
    save(dest/'verification.json',{f.name:digest(f) for f in dest.iterdir()})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('private',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    publish(args.private,args.out)
