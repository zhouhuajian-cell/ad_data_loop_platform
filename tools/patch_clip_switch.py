"""Small source-equivalent edits against the production-only Vue build."""
from pathlib import Path
import hashlib
import sys

folder=Path(sys.argv[1])
def load(name,digest):
    raw=(folder/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("unexpected asset "+name)
    return raw.decode()


def change(old,new):
    global body
    if body.count(old)!=1:
        raise ValueError(old)
    body=body.replace(old,new)


body=load("ClipFlow-7kA1pkB8.js","7345cfe36f3e1496abf7b5dfd0eb9f49d17eec81319b30bb52e2ae62bdd286b6")
change('all_dims:"1",scope:Le.value','all_dims:"1",view:"options",scope:Le.value')
change('else f=await fetch("/api/clip-flow?"+r,{signal:e.signal});','else{if(!Ce.value)r.set("view","cards");f=await fetch("/api/clip-flow?"+r,{signal:e.signal})}')
change('L.value="",c(w.project),!B.value','L.value="",Ce.value&&c(w.project),!B.value')
change('t=>Ce.value=!Ce.value,["stop"]','t=>{Ce.value=!Ce.value;if(Ce.value){c(F.value);if(!J && (!k.value||k.value.view==="cards"))V(H.value)}},["stop"]')
change('function gl(){Ue.value=""','function gl(){if(k.value&&k.value.project!==F.value){je?.abort();xe="";Oe.value={};k.value={projects:k.value.projects,items:[],jobs:{},page:1,total:0};H.value=1}Ue.value=""')
change('class:"btn secondary","aria-expanded":Ce.value,onClick:e[18]', 'class:"btn secondary","aria-expanded":Ce.value,onClick:e[18]')
(folder/"clip.mjs").write_bytes(body.encode())

body=load("FrameScreen-7d36fab6bcf5.js","7d36fab6bcf58039758df9cb63cd11a75b4723b38fde6c8332ba1e2309d3f76e")
change('function ut(t){a.value=t,Se.value=[t,...Se.value.filter(e=>e.id!==t.id)]}', '''
function taskStorage(){return "screen-last:"+h.mode+":"+F.value}
function syncTaskLink(id){
 if(h.reviewBatch||!F.value||fe.query.tab!=="objects"||oe.value)return;
 if(fe.query.group===F.value&&(fe.query.screenJob||"")===id)return;
 const query={...fe.query,group:F.value,screenJob:id||undefined,source:undefined,quick:undefined};
 q.replace({path:fe.path,query});
}
function ut(t){
 a.value=t;
 Se.value=[t,...Se.value.filter(e=>e.id!==t.id)];
 if(!h.reviewBatch&&F.value&&t.id){
   localStorage.setItem(taskStorage(),t.id);
   syncTaskLink(t.id);
 }
}
const projectWait=f(false);
let projectEpoch=0;
''')
change('async function jl(){var e,i,v,p;if(h.reviewBatch){await ue("road-rc3");return}', '''async function jl(){var e,i,v,p;if(h.reviewBatch){await ue("road-rc3");return}
const epoch=++projectEpoch;projectWait.value=true;He.value=null;W.value=false;''')
change('if(!a.value&&fe.query.screenJob&&fe.query.group&&bl&&(F.value=String(fe.query.group))','if(!a.value&&fe.query.group&&bl&&(F.value=String(fe.query.group))')
change('Se.value.length&&await ue(String($||Se.value[0].id))','''Se.value.length?await ue(String($||Se.value.find(item=>item.id===localStorage.getItem(taskStorage()))?.id||Se.value[0].id)):syncTaskLink("")''')
change('catch(y){O.value=y.message}}Le(()=>h.mode,jl)', 'catch(y){if(epoch===projectEpoch)O.value=y.message}finally{if(epoch===projectEpoch)projectWait.value=false}}Le(()=>h.mode,jl)')
change('il.value?(n(),s("p",Hs,o(il.value),1))','projectWait.value?(n(),s("p",{key:"project-wait",class:"muted",role:"status"},"正在读取项目任务…")):il.value?(n(),s("p",Hs,o(il.value),1))')
change('fine?.completed?stat("已细分",fine.classified+" 框"):null,','''fine?.completed?stat("已细分",fine.classified+" 框"):
        !cfg.tsr_route&&job.state==="review"&&cfg.labels?.some(x=>x.trim()==="交通标牌")?
          u("span",{class:"rc-stat",title:"历史任务仅保存检测框，没有细分类结果"},"未细分"):null,''')
change('s("div",uo,[He.value?', 's("details",uo,[u("summary",null,"学习记录"),He.value?')
(folder/"frame.mjs").write_bytes(body.encode())
