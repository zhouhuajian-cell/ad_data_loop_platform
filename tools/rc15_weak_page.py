"""Build a private, self-contained supplement with actual counts and review evidence."""
from pathlib import Path
import json,hashlib,zipfile,html,shutil,os,sys

CLASSES={'E_SIGN_PEDESTRIAN_ZONE_END':'解除行人降速','E_SIGN_BICYCLE_STREET_END':'解除非机动车降速','E_SIGN_CITY_LIMIT':'城市限速'}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ratio(n,d):
    return ('%.2f%%'% (100*n/d)) if d else '—'


def table(headers,rows):
    def cells(tag,values):
        return ''.join('<'+tag+'>'+html.escape(str(a))+'</'+tag+'>' for a in values)
    return '<div><table><thead><tr>'+cells('th',headers)+'</tr></thead><tbody>'+''.join('<tr>'+cells('td',r)+'</tr>'for r in rows)+'</tbody></table></div>'


def build(src,dest):
    if not (src.resolve()==src and dest.resolve()==dest and src.drive.upper()==dest.drive.upper()=='C:'):
        raise ValueError('local C drive only')
    if digest(src/'result.json')!='6ff9d69a033775a7f8140085930138b6541f636fb0e661e52bdf0857a2f89561':
        raise ValueError('candidate drift')
    raw=read(src/'result.json')
    panels=raw['panels'];site=panels['site'];nine=read(src/'weak-nine.json')
    official=read(src/'readout.json')
    lookup={k:{s:(gt,out) for s,b,gt,out in v} for k,v in site['weak'].items()}
    names={t['code']:t['cn_name'] for t in raw['taxonomy']}
    txt="""<!doctype html><html lang="zh-CN"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>RC15 · 三类误判复盘</title>
<style>body{max-width:1080px;margin:0 auto;padding:24px;background:#f3f7f8;color:#19384a;font:16px/1.75 system-ui}header{background:#103e47;color:white;padding:22px;border-radius:14px}h1{font-size:27px;margin:4px 0}h2{font-size:21px;margin-top:28px}a{color:#006859}div{overflow:auto}table{width:100%;white-space:nowrap;border-collapse:collapse;font-size:14px;background:white}td,th{border-bottom:1px solid #e1eaee;padding:9px;text-align:right}th{background:#d7e8ea}td:first-child,th:first-child{text-align:left}img{display:block;width:100%;max-width:900px;margin:auto}summary{cursor:pointer;color:#006859;margin:14px 0}small{color:#536775}</style>
<header>ADLoop　/　RC15　/　弱类实拍<h1>同一批 9 个目标，语义找回 7 个</h1>历史集预测为这三类的 55 个中近景框仅 7 个匹配原标。奥捷封存集没有这三类的中近景阳性，不能据此批准上线。</header>
<p><a href="index.html">查看奥捷整帧报告</a>　·　<a download href="internal-84.zip">下载 84 张自采训练裁图与清单</a>　·　<a href="references.json">外部素材来源清单</a></p>
<h2>一　补了哪些样本</h2>"""
    tracks=read(src/'selected.json')
    sources=read(src/'references.json')['labels']
    if len({r['sha'] for r in tracks})!=84 or len({r['sha']for r in sources})!=298:raise ValueError('count')
    txt+=table(['类别','原训练框','自采新增','相关事件','外部裁图','本次新增'],[[label,old,sum(t['code']==k for t in tracks),
         len({t['event'] for t in tracks if t['code']==k}),sum(t['code']==k for t in sources),
         sum(t['code']==k for t in tracks+sources)]for (k,label),old in zip(CLASSES.items(),(22,17,304))])
    txt+="""
<p>自采帧由训练原标定位邻帧，经过匹配和 AI 目检。每个事件的多张图可能是同一块牌，只适合裁图训练。Panoramax 外部训练包来自比利时、荷兰和瑞士，CC BY-SA 4.0，来源与处理记录在清单中，未分发外部原图。</p>
<details><summary>展开 84 张自采图</summary><img src="selected.jpg" alt="自采裁图，编号是事件和邻帧索引"></details>
<h2>二　逐张复盘</h2><p>下图与表格按编号对应。最初 9 个目标都已定位。5 个行人解除原标均为模糊，余下 4 个为清晰。两张城市牌都写着 Wien，样本不能代表全部样式。</p>"""
    rows=[]
    for i,t in enumerate(nine):
        gt=t['code']
        answers=[lookup[k][t['sha']] for k in ('P','control','real','extended','candidate')]
        if any(q[0]!=gt for q in answers):raise ValueError('label mismatch')
        rows.append([i+1,t['country'],CLASSES[gt]]+['✓' if c==gt else names.get(c,c) for _,c in answers])
    txt+=table(['序号','国家','原标','RC14-P','对照','自采组','混合组','RC15'],rows)
    txt+='<details open><summary>查看九张原图局部</summary><img src="weak-nine.jpg" alt="九个原始标牌"></details>'
    txt+='<h2>三　找回和误报一起看</h2>'
    rows=[]
    for mode in ('M','P','control','real','extended','candidate'):
        v=site['data'][mode]['all']['combined']['RARE']
        rows.append([raw['modes'][mode],v['tp_gt'],v['pred'],v['pred']-v['tp_pred'],ratio(v['tp_pred'],v['pred']),ratio(v['tp_gt'],v['gt'])])
    txt+=table(['方案','正确找回 / 9','预测数','未匹配或错类','精确率','召回率'],rows)
    txt+='<p>历史 6,666 帧的对照、自采组、混合组固定 RC13 检测框，仅改变专项分类训练组成。三组均按相同种子训练三次。混合组以部分外部样本替换自采抽样。最终候选另加复核规则，提升无法全归因于新增帧。Other 标签中也有疑似漏标，未改原标。</p>'
    txt+='<h2>四　独立裁图的额外检验</h2><p>Panoramax 验证分区保留 14,871 张，其中三类阳性 68 张。其余类别作为反例。只评分类，阈值统一为 0.90。反例实验在看到第一轮结果后开展，属于补充诊断，未计入封存集。</p>'
    trials=[('原版',official['scores']['base']['0.9']),('自采组',official['scores']['real']['0.9']),('混合组',official['scores']['extended']['0.9']),('线性反例模型',read(src/'contrast.json')['val']['0.9']),('专项反例模型',read(src/'separate.json')['val']['0.9'])]
    rows=[]
    for lab,trial in trials:
        items=[trial[k] for k in CLASSES]
        a,b,n=[sum(v.get(f,0) for v in items)for f in ('tp','pred','gt')]
        if n!=68:raise ValueError('ground truth')
        rows.append([lab]+[str(v.get('tp',0))+'/'+str(v['gt']) for v in items]+[b,ratio(a,b),ratio(a,n)])
    txt+=table(['方案','行人解除','非机动车解除','城市限速','预测数','精确率','召回率'],rows)
    txt+='<p>专项反例模型在 0.90 阈值下的外部裁图上达到 63/65 正确预测、63/68 正确找回，但固定历史检测框回测只认对 1/9，不能直接替换整帧候选。该实验未改动封存集，也没有上线。</p>'
    txt+='<h2>五　400 帧封存实采的错误证据</h2><p>下图青色框是预测或原标。定位误报图中包括疑似未标的真实路牌、局部内框及重复框，不能把所有未匹配都当背景干扰。漏定位图的数值是该目标与原始候选的最大 IoU。</p>'
    for fn,title in [('fp-000.jpg','53 个未匹配定位框'),('semantic-000.jpg','32 个已定位错类'),('fn-000.jpg','漏定位 1–60'),('fn-060.jpg','漏定位 61–120'),('fn-120.jpg','漏定位 121–132')]:
        txt+=f'<details><summary>{title}</summary><img loading="lazy" src="{fn}" alt="{title}"></details>'
    txt+='<h2>六　无中近景参考牌但有检出的三帧</h2><p>逐图回看。上图是货车尾部限速贴纸误检，中图参考短边 23 像素、预测 24 像素，跨过分档线，下图疑似参考漏标的倒三角牌。原始盲审计数保持不变。此复查为 AI 目检。</p><img src="road-check.jpg" alt="三帧道路误差复核">'
    txt+='<small>RC15 · 仅离线验证 · 原标和候选均可追溯</small></html>'
    for fn in ['road-check.jpg','weak-nine.jpg','selected.jpg','references.json','internal-84.zip','fp-000.jpg','fn-000.jpg','fn-060.jpg','fn-120.jpg','semantic-000.jpg']:
        target=dest/fn
        if not target.exists():shutil.copyfile(src/fn,target)
        if digest(target)!=digest(src/fn):raise ValueError(fn)
    with zipfile.ZipFile(dest/'internal-84.zip')as z:
        if z.testzip() or len(z.namelist())!=85:raise ValueError('archive')
    out=dest/'weak.html'
    if out.exists():
        if out.read_text('utf8')!=txt:raise ValueError('Existing weak report differs')
    else:
        with out.open('x',encoding='utf8')as f:f.write(txt)
    page=dest/'index.html'
    body=page.read_text('utf8')
    if 'href="weak.html"' not in body:
        anchor='<a download href="comparison.csv">'
        if body.count(anchor)!=1:raise ValueError('Expected a single RC15 report')
        body=body.replace(anchor,'<a href="weak.html">弱类实拍与错例</a>'+anchor)
        page.write_text(body,encoding='utf8')


if __name__=='__main__':
    build(*[Path(s).absolute().resolve()for s in sys.argv[1:]])
