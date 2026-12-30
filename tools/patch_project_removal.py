"""Apply the project count/confirmation flow to the current frame screen."""
from pathlib import Path
from hashlib import sha256
import sys

def build(source,out):
    raw=source.read_bytes()
    if sha256(raw).hexdigest()!="ee8b2e86d2330c74aed9fa05b2daeceafb48f90cd0efa60aee750f999d70aba3":
        raise ValueError("unexpected frame screen")
    text=raw.decode()
    def change(a,b):
        nonlocal text
        if text.count(a)!=1:raise ValueError(a)
        text=text.replace(a,b)
    change('vl=f(!1);function xl','vl=f(!1),removalPlan=f(null);function xl')
    change("l=>vl.value=!vl.value","()=>planRemoval()")
    change("async function Aa(){",'''async function planRemoval(){
        if(vl.value){vl.value=false;return}
        if(!Ae.value||d.value||F.value==="legacy")return;
        d.value=true;V.value="";
        try {
            const result=await se("",{action:"preview_delete_project",group:F.value});
            if(result.job.id===F.value){removalPlan.value=result.job;vl.value=true}
        }catch(err){V.value=err.message}finally{d.value=false}
    }
    async function Aa(){if(!removalPlan.value||removalPlan.value.id!==F.value)return;''')
    change('await se("",{action:"delete_project",group:F.value})',
           'await se("",{action:"delete_project",group:F.value,confirmation:removalPlan.value.confirmation})')
    change('」？源文件和已有任务保留。','」及全部 "+o(removalPlan.value.count)+" 个任务和任务结果？不可恢复。保留源文件、索引和缓存。')
    i=text.index("async function Aa(){")
    j=text.index("async function Ja()",i)
    text=text[:i]+text[i:j].replace("catch(t){V.value=t.message}", "catch(t){vl.value=false;V.value=t.message}")+text[j:]
    change('tasks:Ee.value,"task-label":P.value?', 'tasks:Ee.value,newProject:P.value?void 0:()=>{if(!d.value){oe.value=false;Lt()}},"task-label":P.value?')
    change('n("button",{class:"btn secondary",disabled:d.value,onClick:e[37]', 'P.value?n("button",{class:"btn secondary",disabled:d.value,onClick:e[37]')
    change('},"新建项目",8,$s),','},"新建项目",8,$s):r("",!0),')
    change('a.value.fps||a.value.reused||a.value.rejected_repeat?', 'a.value.fps||a.value.reused||a.value.rejected_repeat||a.value.cache_hits||a.value.cache_misses||a.value.cache_unavailable?')
    change('n("span",Cu,[a.value.fps?', 'n("span",Cu,[k(a.value.cache_unavailable?"缓存不可用，已转实时检测 ":a.value.cache_hits||a.value.cache_misses?"检测缓存命中 "+o(a.value.cache_hits||0)+" 帧 · 新推理 "+o(a.value.cache_misses||0)+" 帧　":"",1),a.value.fps?')
    out.write_bytes(text.encode())

def controls(src,out):
    raw=src.read_bytes()
    assert sha256(raw).hexdigest()=="e1838f70090a20588f2989e518106a2b5f33466208a7fa09353d2be8ace6cc14"
    s=raw.decode().replace('tasks:{},taskLabel:{}','tasks:{},taskLabel:{},newProject:{}')
    k='T(c,{to:t.tasks}'
    assert s.count(k)==1
    s=s.replace(k,'t.newProject?(m(),p("button",{type:"button",class:"mining-more",onClick:t.newProject},"新建项目",8,["onClick"])):'+k)
    out.write_bytes(s.encode())

if __name__=="__main__":
    build(*map(Path,sys.argv[1:3]))
    controls(*map(Path,sys.argv[3:5]))
