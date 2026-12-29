"""Build a local report comparing country routes on identical frames."""
import csv, json, sys, shutil
from pathlib import Path
from rc11_common import check,digest

COUNTRIES=dict(AT='奥地利',CZ='捷克',BR='巴西',DE='德国',ID='印度尼西亚',RO='罗马尼亚',
               RU='俄罗斯',SK='斯洛伐克',TH='泰国',all='合计')
PANELS=dict(native='九国实采 · AI 参考标注',external='九国外部图',site='七国历史正样本')
BANDS=dict(combined='中近景',medium='中景',near='近景')
ROUTE={'AT':'MLF+','CZ':'ML'}
FIELDS=['frames','tp_pred','pred','tp_gt','gt']


def totals(rows):
    out={k:sum(v[k] for v in rows) for k in FIELDS}
    out['p']=out['tp_pred']/out['pred'] if out['pred'] else None
    out['r']=out['tp_gt']/out['gt'] if out['gt'] else None
    return out


def rows(table,band):
    refs=[];routes=[]
    for cc in COUNTRIES:
        if cc=='all':continue
        key=cc+'/M/'+band
        if key not in table:continue
        a=table[key]
        b=table[cc+'/'+ROUTE.get(cc,'M')+'/'+band]
        if cc not in ROUTE:check(a==table[cc+'/MLF+/'+band]==table[cc+'/ML/'+band],'route drift')
        check(a['gt']==b['gt'] and a['frames']==b['frames'],'denominator')
        refs.append(a);routes.append(b)
        yield cc,a,b
    check(totals(refs)==table['all/M/'+band],'aggregation')
    yield 'all',totals(refs),totals(routes)


def pct(x):
    return '—' if x is None else f'{x*100:.2f}%'


def delta(a,b):
    return '—' if None in (a,b) else f'{100*(b-a):+.2f}'


def render(home,dest):
    data=json.loads((home/'result.json').read_bytes())
    detail=json.loads((home/'detail.json').read_bytes())
    for f,key in data['inputs'].items():check(digest(home/f)==key,'input changed')
    check(dest.resolve()==dest and home.resolve()==home and dest.drive.upper()=='C:' and not dest.exists(),'new local folder only')
    dest.mkdir()
    sections=[];sheet=[];other=[]
    for name,title in PANELS.items():
        tab=data['tables'][name]
        for band,label in BANDS.items():
            head=['地区','帧数','原 P','候选 P','ΔP','原 R','候选 R','ΔR','正确预测 / 预测','找回 / 应检']
            body=[]
            for cc,a,b in rows(tab,band):
                vals=[COUNTRIES[cc],a['frames'],pct(a['p']),pct(b['p']),delta(a['p'],b['p']),
                      pct(a['r']),pct(b['r']),delta(a['r'],b['r']),f"{b['tp_pred']} / {b['pred']}",f"{b['tp_gt']} / {b['gt']}"]
                sheet.append([title,label,cc,ROUTE.get(cc,'组合' if cc=='all' else 'M')]+vals+[a[k] for k in FIELDS[1:]])
                body.append('<tr>'+''.join('<td>'+str(x)+'</td>' for x in vals)+'</tr>')
                if band=='combined' and cc=='all':print(name,vals)
            table='<div><table><tr>'+''.join('<th>'+x+'</th>' for x in head)+'</tr>'+''.join(body)+'</table></div>'
            if band=='combined':sections.append('<h2>'+title+'</h2>'+table)
            else:sections.append('<details><summary>'+label+'明细</summary>'+table+'</details>')
        for cc in ROUTE:
            for source in [data,detail]:
                if name not in source['tables']:continue
                for k,v in source['tables'][name].items():
                    c,m,band=k.split('/')
                    if c==cc and band=='combined' and (source is data or 'D' in m):
                        other.append([title,cc,m,pct(v['p']),pct(v['r'])]+[v[x] for x in FIELDS])
    for file,columns,items in [('countries.csv',['样本','范围','代码','方案']+head+['原正确预测','原预测','原找回','原应检'],sheet),
                               ('experiments.csv',['样本','代码','方案','P','R']+FIELDS,other)]:
        with (dest/file).open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(columns);w.writerows(items)
    page="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>RC13 · 奥捷中近景复盘</title>
<style>body{max-width:1120px;margin:auto;padding:24px;color:#152b42;background:#f4f7fa;font:16px/1.75 system-ui}header{color:white;background:#10324a;padding:24px;border-radius:15px}h1{font-size:26px;margin:6px 0}h2{font-size:21px}a,summary{color:#006a71;cursor:pointer}div{overflow:auto}table{font-size:14px;width:100%;border-collapse:collapse;background:white;white-space:nowrap}td,th{padding:8px;text-align:right;border-bottom:1px solid #d8e3eb}td:first-child,th:first-child{text-align:left}tr:nth-child(2),tr:nth-child(3){background:#dcf4ef}tr:last-child,th{background:#e8eff6;font-weight:bold}details{margin-top:10px}img{width:100%}</style>
<header>TSR · RC13　/　2026.12.29　/　离线评估<h1>奥捷中近景漏检复盘</h1>两国均未达到 P ≥ 95%、R ≥ 90%。保留线上 RC10M。实采找回 48 / 67，原版 26 / 67。</header>
<p><a href="countries.csv">下载分国明细</a>　<a href="experiments.csv">下载各方案比较</a>　<a href="#audit">查看未覆盖样本</a></p>
<p>奥地利采用 MLF+，捷克采用 ML，其他七国复用原版 M。按本轮观察选出的组合仅供研究。表内为定位精确率和召回率，差值单位为百分点。短边 24–47 像素为中景，48 像素起为近景。全帧 IoU ≥ 0.50 一对一匹配，P 按预测框尺寸分组，R 按参考框尺寸分组，两项命中数可不同。</p>
<p>实采奥地利增加 15 个命中，捷克增加 7 个。外部集两国精确率分别损失 2.06、10.48 个百分点。历史集均为有牌帧，不能据此估算空帧误报。旧样本已多次分析，尤其捷克实采只有 18 个目标。</p>"""+''.join(sections)+"""
<h2>实验与限制</h2><p>M 为 RC10M，L 为 RC10L，F 为从 RC10M 微调的奥捷局部模型，+ 表示底板轮廓修正，D 为 1024 像素大模型分块补检。D 仅做实采、外部复核。融合系数和分界值用 475 张开发图及 85 张弱负图拟合，缺捷克开发正样本。开发集 P 达标不能保证换场景达标。采用一次训练，未评估不同随机种子波动。</p>
<h2 id=audit>四路原始候选均未覆盖的 22 个目标</h2>
<p>绿色框为原参考标注，数值是加外轮廓修正前所有原始候选中最大的 IoU。图 02、03 通过底板修正找回，图 06 仍有底板与内框的差异。部分样本存在低照、遮挡和截断。仅供诊断，未改标注、删样本或放宽 IoU。</p>
<img alt="22个未覆盖标注的局部图" src="uncovered.jpg"></html>"""
    (dest/'index.html').write_text(page,encoding='utf8')
    shutil.copyfile(home/'uncovered.jpg',dest/'uncovered.jpg')
    checks={p.name:digest(p) for p in dest.iterdir()}
    (dest/'checksums.json').write_text(json.dumps(checks),encoding='utf8')


if __name__=='__main__':render(*[Path(x).absolute().resolve() for x in sys.argv[1:]])
