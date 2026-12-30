"""Build a local, self-contained crop viewer with six optional full-frame pairs."""
from pathlib import Path
import base64, json, hashlib, sys

def viewer(directory):
    pairs=json.loads((directory/"pairs.json").read_bytes())
    assert len(pairs)==123
    for p in pairs:
        for side in ("before","after"):
            value=(directory/(p["id"]+"-"+side+".jpg")).read_bytes()
            assert value.startswith(b"\xff\xd8")
            p[side]="data:image/jpeg;base64,"+base64.b64encode(value).decode()
        if p["full"]:
            for side,attr in [("real","source_sha"),("sim","sim_sha")]:
                assert hashlib.sha256((directory/(p["id"]+"-"+side+".jpg")).read_bytes()).hexdigest()==p[attr]
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TSR 实采与仿真对照</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f6f8;color:#132b40;font:15px system-ui,'Microsoft YaHei',sans-serif}
main{max-width:1220px;margin:auto;padding:24px}small,p{color:#54677a;line-height:1.7}h1{font-size:27px;margin:5px 0}
nav,footer{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin:18px 0}
button,select,a{font:inherit;background:white;border:1px solid #ccd6de;color:inherit;border-radius:7px;padding:7px 13px;text-decoration:none;cursor:pointer}
button:disabled{opacity:.42;cursor:auto}#pos{margin-left:auto;font-variant-numeric:tabular-nums}
section{display:grid;gap:14px;grid-template-columns:repeat(2,minmax(0,1fr))}
figure{margin:0;padding:12px;background:#fff;border-radius:10px;border:1px solid #dce4eb}
figcaption{margin-bottom:10px;font-size:18px;font-weight:600}figure+figure figcaption{color:#007665}
img{display:block;width:100%;object-fit:contain;max-height:49vh;border-radius:4px}
aside{display:flex;gap:8px;overflow:auto;padding:6px 0}aside button{padding:4px;min-width:70px}
aside button[aria-current=true]{outline:2px solid #007b70}aside img{height:54px}
#info{font-variant-numeric:tabular-nums}footer>span{flex:1}#full{background:#006b63;color:#fff}
@media(max-width:640px){main{padding:12px}section{gap:5px}figure{padding:6px}figcaption{font-size:13px}#pos{margin:0}}
</style>
<main>
<small>TSR　/　2026.12.30　/　奥地利与捷克 · 2M</small>
<h1>实采与仿真对照</h1>
<p>123 对同位置局部图，来自 6 类替换结果。前 6 对可查看全分辨率道路场景。仅用于离线研究，未作正式交付。</p>
<nav><select id="country" aria-label="国家"><option value="">全部国家</option><option value="AT">奥地利</option><option value="CZ">捷克</option></select>
<select id="type" aria-label="目标牌义"><option value="">全部目标</option></select><button id="full">查看整帧</button>
<span id="pos"></span><button id="prev">← 上一对</button><button id="next">下一对 →</button></nav>
<section><figure><figcaption id="left"></figcaption><img id="a" alt="实采图"></figure>
<figure><figcaption id="right"></figcaption><img id="b" alt="仿真图"></figure></section>
<footer><span id="info"></span><a id="real" target="_blank">打开原图</a><a id="sim" target="_blank">打开仿真图</a></footer>
<aside id="thumbs"></aside><p>QC3 分数为独立模型在仿真图上的定位置信度，IoU 表示检测框与替换框的重叠度。两者均不代表细分类准确率。方向键可翻页。</p>
</main>
<script>
const dataset=DATA, el=id=>document.getElementById(id);
let rows=dataset,index=0,whole=false;
for(const name of new Set(dataset.map(r=>r.target)))el('type').add(new Option(name,name));
function draw(){
 const r=rows[index];
 el('pos').textContent=rows.length?(index+1)+' / '+rows.length:'0 / 0';
 el('prev').disabled=!index;el('next').disabled=index+1>=rows.length;
 document.querySelector('section').hidden=!r;document.querySelector('section').style.display=r?'grid':'none';
 for(const k of ['real','sim','full'])el(k).hidden=!r?.full;
 if(!r){el('info').textContent='此组合没有合格样本。';return}
 el('left').textContent='实采 · '+r.original;el('right').textContent='仿真 · '+r.target;
 for(const [k,node,source] of [['real','a','before'],['sim','b','after']]){
   el(k).href=r.id+'-'+k+'.jpg';el(node).src=whole&&r.full?el(k).href:r[source];
 }
 el('full').textContent=whole?'查看局部':'查看整帧';
 el('info').textContent=r.id+'　'+(r.country==='AT'?'奥地利':'捷克')+'　QC3 '+r.score.toFixed(3)+'　IoU '+r.iou.toFixed(3)+'　像素检查通过';
 [...el('thumbs').children].forEach((b,i)=>b.setAttribute('aria-current',String(i===index)));
 const t=el('thumbs').children[index];el('thumbs').scrollLeft=t.offsetLeft-el('thumbs').offsetLeft-150;
}
function reset(){
 rows=dataset.filter(r=>(!el('country').value||el('country').value===r.country)&&(!el('type').value||el('type').value===r.target));
 index=0;whole=false;el('thumbs').replaceChildren();
 rows.forEach((r,i)=>{const b=document.createElement('button'),im=document.createElement('img');im.src=r.after;im.alt=r.target;b.append(im,r.id);b.onclick=()=>show(i);el('thumbs').append(b)});draw()
}
function show(i){if(i>=0&&i<rows.length){index=i;whole=whole&&rows[i].full;draw()}}
el('country').onchange=el('type').onchange=reset;
el('prev').onclick=()=>show(index-1);el('next').onclick=()=>show(index+1);el('full').onclick=()=>{whole=!whole;draw()};
document.onkeydown=e=>{if(e.target.tagName!=='SELECT'&&e.key==='ArrowRight')show(index+1);if(e.target.tagName!=='SELECT'&&e.key==='ArrowLeft')show(index-1)};
reset();
</script></html>"""
    (directory/"index.html").write_text(html.replace("=DATA,","="+json.dumps(pairs,ensure_ascii=False)+","),encoding="utf8")
if __name__=="__main__":viewer(Path(sys.argv[1]))
