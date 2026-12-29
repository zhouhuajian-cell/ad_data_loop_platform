"""Offline joint closure. Read only frozen metrics, readbacks and the decision record."""
from pathlib import Path
from collections import Counter
from html import escape
import json,os,sys,csv,hashlib,zipfile

CC={'all':'合计','RO':'罗马尼亚','AT':'奥地利','BR':'巴西','CZ':'捷克','DE':'德国','ID':'印度尼西亚','RU':'俄罗斯','SK':'斯洛伐克','TH':'泰国'}


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pct(top,bottom):
    return f'{100*top/bottom:.2f}%' if bottom else '—'


def pair(x):
    return pct(x.get('tp_pred',x.get('true_predictions',0)),x.get('pred',x.get('predicted',0)))+' / '+pct(x.get('tp_gt',x.get('found',0)),x['gt'])


def total(items):
    return sum((Counter(r) for r in items),Counter())


def rows(head,lines):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(k)+'</th>'for k in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(x))+'</td>'for x in r)+'</tr>'for r in lines)+'</tbody></table></div>'


def assemble(base,final=False):
    base=base.resolve()
    if base!=Path.home()/'ADLoop/rc11-private/rc12' or base.drive.upper()!='C:':
        raise ValueError('local workspace only')
    folder=base/'ro-prelabel-02'
    receipt=read(folder/'receipt.json')
    if not receipt['verified'] or receipt['training_eligible'] or receipt['status_counts']!={'qualified':15,'pending':15,'rejected':0}:
        raise ValueError('check actual delivery and approval fields')
    with zipfile.ZipFile(folder/'delivery.zip') as z:
        if z.testzip() or len(z.namelist())!=receipt['entries']:raise ValueError('invalid ZIP')
    sem=read(base/'signnet/report.json')
    geo=read(base/'signnet/bands.json')
    if geo['reference']!=digest(base/'signnet/report.json'):raise ValueError('score mismatch')
    bands=geo['group']
    stats=read(base/'range/metrics.json')
    short={(x['model'],x['cc'],x['lo'],x['hi']):x for x in stats}
    def lookup(a,cc,lo=24,hi=10000):
        return short[a,cc,lo,hi]
    html=['''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>交通标牌 · 中近景验收</title><style>
*{box-sizing:border-box}body{font:14px/1.65 system-ui,"Microsoft YaHei",sans-serif;margin:0;color:#133243;background:#f1f5f6;font-variant-numeric:tabular-nums}header{background:#103442;color:#fff;padding:28px 0}main,.wrap{max-width:1220px;width:95%;margin:auto}h1,h2,h3,p{margin:6px 0}h1{font-size:clamp(22px,3vw,34px);line-height:1.35}h2{font-size:20px}header p{color:#c5e2eb}.tag{font-size:12px;color:#9eead3;font-weight:bold;letter-spacing:.1em}section,.tile{background:white;padding:18px 22px;border-radius:12px;border:1px solid #dce6eb;margin:14px 0}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.tile b{display:block;font-size:23px;margin:5px 0}.tile span,small{color:#4f6e80}.cards .tile{margin:16px 0 0}a{display:inline-block;margin:4px 8px 4px 0;color:#075676;padding:6px 12px;border:1px solid #b7ceda;border-radius:6px;text-decoration:none;font-weight:600}a:hover{background:#eef8fc}a.primary{background:#006d60;color:white}.caution{background:#fff4e0;color:#93441d;padding:10px 14px;border-radius:8px;margin:10px 0}.scroll{overflow:auto;margin:12px 0}table{white-space:nowrap;font-size:13px;width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #dce6eb;text-align:right;padding:8px 11px}th{background:#e8f1f5;color:#456578}td:first-child,th:first-child{text-align:left}tbody tr:first-child{background:#eff8fa;font-weight:650}tbody tr:hover{background:#f2f9fd}.note{color:#456578;font-size:13px}footer{font-size:12px;padding:13px 0 30px}summary{cursor:pointer;color:#076087} @media(max-width:750px){.cards{grid-template-columns:1fr;gap:4px}.tile,section{padding:13px}.cards .tile{margin-top:7px}}
</style></head><body><header><div class="wrap"><div class="tag">ADLOOP　/　TSR　/　2026-12-29</div><h1>交通标牌 · 中近景识别与交付</h1>
<p>保留 RC10M 线上检测。新模型仅供离线评估，未获得全类别验收通过。</p></div></header><main>''']
    html.append('<div class="cards">')
    for title,x,note in [('中景定位 P / R',lookup('M','all',24,48),'24–47 像素 · 九国实采'),('近景定位 P / R',lookup('M','all',48,10000),'48 像素及以上 · 九国实采'),('近景完整牌义 P / R',bands['all']['near'],'48 像素及以上 · 七国旧验证')]:
        html.append('<div class="tile"><span>'+title+'</span><b>'+pair(x)+'</b><small>'+note+'</small></div>')
    html.append('''</div><section><h2>01　检测 → 识别 → 仿真 → 交付</h2>
<p>罗马尼亚专项 30 张均从原图复现合成 JPEG，原图及合成图各 30 次重新定位。首次复核 16 张过街图案保留、14 张速度值变化。引入独立分类结果后，将两个分歧单列。</p>
<div class="caution">15 张同功能预标注，13 张改值研究，2 张分歧待核。全部缺少全帧人工真值，0 张正式训练合格。没有改写原始包。</div>
<p>第 585 张合成过街牌被识别为高速入口，第 883 张原牌的 130 被读成 100。另有第 86 张反例，过街牌被替换为蓝底 60，已排除。来源为图像参考，不据此推断道路法定速度。</p>
<a class="primary" href="verified.html">查看 30 张同帧证据</a><a href="ro-prelabel-02/delivery.zip">下载分层预标注 ZIP</a><a href="ro-prelabel-02/receipt.json">校验回执</a>
</section><section><h2>02　九国中近景定位</h2>
<p>固定原国家置信度阈值及 IoU ≥ 0.50。H 加入真实难例，S 用同样的框换入困难成像版本。模型列为短边至少 24 像素的精确率 / 召回率。</p>''')
    table=[]
    for c,n in CC.items():
        table.append([n,lookup('M',c)['gt'],pair(lookup('M',c,24,48)),pair(lookup('M',c,48,10000))]+[pair(lookup(a,c))for a in 'MHS'])
    html.append(rows(['国家','应检框','原版中景','原版近景','RC10M 合计','H 合计','S 合计'],table))
    html.append('''<p class="note">全部 572 张为 1920×1080 实采图，使用历史 AI 视觉参考。精确率按预测框尺寸分档，召回率按原标框尺寸分档。两侧框跨档时分子可以不同。先在全图完成一对一匹配，再分档。画面大小只是距离代理，无法换算为米。</p>
<a href="comparison/index.html">原始九国对照</a><a href="range/按尺寸统计.csv">尺寸分项 CSV</a></section>
<section><h2>03　中近景语义识别</h2>
<p>下表使用七国 6,666 张旧验证正例图，按 XML 的 34 个业务类计分。Other 与 Hard_recog 单列。没有罗马尼亚和印度尼西亚真值。不同相机与分辨率下，相同像素档对应的实际距离会变化。</p>''')
    table=[]
    for c in ['all','AT','BR','CZ','DE','RU','SK','TH']:
        by=bands[c]
        x=total([by['medium'],by['near']])
        table.append([CC[c],x['gt'],pair(by['medium']),pair(by['near']),pair(x),x['gt']-x['located'],x['located']-x['tp_gt'],str(x['speed_ok'])+' / '+str(x['speed'])])
    html.append(rows(['国家','应识别','中景 P / R','近景 P / R','合计 P / R','未定位','已定位认错','限速数字命中'],table))
    html.append('''<p class="note">数字分母限于有可靠读数的最大限速原标，必须同时命中位置、类别与数字。单独给出原标框的分类准确度不能替代整条流程。</p>
<div class="caution">完整链路中，自行车街道结束、行人区结束、城镇起点均没有正确命中。Hard_recog 只有模糊度代理证据，不能作为已验证的第 36 个分类输出。</div>
<a href="signnet/index.html">查看新模型 36 项</a><a href="semantic-audit/index.html">查看旧模型历史记录</a><a href="readability.json">数字可读性验证</a></section>''')
    html.append('<section><h2>04　补检是否值得</h2><p>在中近景可见目标上比较同一批候选。额外召回会增加误报，须同时读 P 和 R。</p>')
    table=[]
    for k,title in [('native','九国实采'),('external','外部图'),('site','旧验证')]:
        raw=read(base/'range/calibrated-results.json')[k]
        aux=read(base/('range/confirmation-'+k+'.json'))['confirmed']
        table.append([title]+[pair(x)for x in [raw['all/baseline/combined'],raw['all/supplement/combined'],aux['all/combined']]])
    html.append(rows(['面板','原版 P / R','低分补检','独立模型确认'],table))
    if final:
        extra=[]
        for panel,title in [('native','九国实采'),('external','外部图'),('site','旧验证')]:
            d=read(base/'verify'/('result-'+panel+'.json'))
            extra.append([title]+[pair(d['all/'+k+'/combined'])for k in ('reference','high_support','with_veto')])
        html.append('<h3>最后一次独立牌面复核</h3><p>从训练集采集的候选单独训练二分类器，包含 18,339 个匹配框、3,065 个未匹配弱负例和 142 个来自已复核负图的检测框。</p>')
        html.append(rows(['中近景','RC10M 原版','高支持度补检','另排强背景'],extra))
        html.append('<p class="caution">补检提高召回，三套面板精确率均有损失。本轮不替换现网。所有选择均为探索性分析，没有用补充盲评调参。</p>')
        html.append('<p><a href="range/中近景复核.csv">下载中近景逐国数据</a></p>')
    html.append('''<p class="note">外部集空帧极少，旧验证全部有牌。不同面板分开判断。</p></section>
    <footer>结果限定当前快照与筛选口径。原牌语义、素材内容和道路适用性分别判断。仅供内部离线复核。</footer></main></body></html>''')
    import re
    text=''.join(html)
    paths=re.findall('href="([^"]+)"',text)
    if not all((base/p).is_file()for p in paths):raise ValueError('missing local links')
    page='final.html' if final else 'TSR.html'
    with (base/page).open('x',encoding='utf8')as stream:stream.write(text)
    with (base/('checksums-final.json' if final else 'checksums.json')).open('x',encoding='utf8')as stream:
        json.dump({p:digest(base/p)for p in [*paths,page]},stream,ensure_ascii=False,indent=2)
    print(len(paths),digest(base/page))

if __name__=='__main__':assemble(Path(sys.argv[1]),'--final' in sys.argv)
