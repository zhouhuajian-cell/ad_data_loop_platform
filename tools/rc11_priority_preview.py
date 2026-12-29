"""Build a network-free rehearsal of the priority component using an isolated cache replay."""
import json
import os
from pathlib import Path
import sys

from rc11_common import check, digest
from rc11_images import manifest

PROJECT=Path(__file__).resolve().parents[1]
UI=PROJECT/'dashboard/static/tsr-loop'


def build(private,out):
    private = private.resolve()
    out = out.resolve()
    check(out.is_relative_to(private) and not out.exists() and private==Path.home()/'ADLoop/rc11-private',
          'fresh private output only')
    task='c001d00005'
    read=lambda name:json.loads((private/'priority/replay1'/name).read_bytes())
    doc=read('prescreen_'+task+'.json')
    p=read('prescreen_prog_'+task+'.json')
    p['results']=doc['results']
    check(p['model']==doc['model'] and p['country']==doc['country']=='RO' and p['done']==p['total']==120,'replay data')
    check(doc['priority_index']['meta']['revision']=='isolated-check','test-only view')
    rows=manifest(private/'metrics/panels1')
    mapping={x['sha']:x['name'] for x in rows if x['country']=='RO'}
    for row in doc['priority_index']['rows']:
        check(digest(private/'metrics/native-inputs'/(mapping[row['sha']]+'.jpg'))==row['sha'],'image drift')
    def rel(path):
        return os.path.relpath(path,out.parent).replace(os.sep,'/')
    payload=dict(task=task,s=p,d=doc,m=mapping,images=rel(private/'metrics/native-inputs'),
                 gallery=rel(private.parent/'platform/数据交付/RC11-RO/00-基线/gallery.html'))
    raw=json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    css=(UI/'index.html').read_text('utf8').split('<style>',1)[1].split('</style>',1)[0]
    script=(UI/'priority.js').read_text('utf8')
    html="""<!doctype html><html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; object-src 'none'">
<title>罗马尼亚 120 张实采 · 分流试用</title><style>@@CSS@@
main{max-width:1320px}header{background:#102f3c;border-radius:12px;padding:20px 24px;color:white}header p{color:#d1e9ec}h1{font-size:24px}header small{color:#89dfce}.meta b{max-width:230px;display:block;text-overflow:ellipsis;white-space:nowrap;overflow:hidden}
</style></head><body>
<main><header><small>ADLoop　／　隔离回放　／　非在线任务</small>
<h1>罗马尼亚 · 120 张实采检测</h1>
<p>使用原版 RC10M 检测分数，按 16 像素方案做界面演练。任务内有 61 张命中，评分时另按旧标注排除忽略区。仅演示分流与本地下载，不会提交仿真任务。</p></header>
<section id="preview"></section></main>
<script>@@JS@@</script><script id="doc" type="application/json">@@DATA@@</script>
<script>
const data=JSON.parse(document.getElementById('doc').textContent)
const sources=new Map(data.d.priority_index.rows.map(r=>[r.path,data.m[r.sha]]))
const src=p=>data.images+'/'+sources.get(p)+'.jpg'
function pic(url,name){
 const a=document.createElement('a'),im=document.createElement('img')
 im.loading='lazy';im.src=url;im.alt=name;a.href=url;a.target='_blank';a.className='pic';a.append(im)
 return a
}
const active=globalThis.TsrPriority.init({element:document.getElementById('preview'),
 request:async()=>data.d,pic,src,go:stem=>{
  const entry=data.d.priority_index.rows.find(r=>r.stem===stem)
  if(entry)window.open(data.gallery+'#'+data.m[entry.sha],'_blank','noopener')
 }})
active.load(data.task,data.s)
</script></body></html>"""
    out.write_text(html.replace('@@CSS@@',css).replace('@@JS@@',script).replace('@@DATA@@',raw),encoding='utf8')
    print('preview',digest(out))


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
