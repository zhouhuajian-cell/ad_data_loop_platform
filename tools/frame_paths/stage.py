from pathlib import Path
import hashlib,shutil
def change(s,a,b):
    assert s.count(a)==1,(a,s.count(a))
    return s.replace(a,b)
s=Path("before/server.py").read_text()
s=change(s,"            from bump_review_dispatch import endpoint as review_endpoint",'''            if q.get("original_paths")==["1"]:
                import frame_paths_export
                return frame_paths_export.endpoint(self,frame_screen)
            from bump_review_dispatch import endpoint as review_endpoint''')
Path("server.py").write_text(s)
shutil.copymode("before/server.py","server.py")
old=next(Path("before").glob("FrameScreen-*.js"))
code=old.read_text()
code=change(code,"async function Gt(t){",'''async function downloadOriginalPaths(){
 if(!a.value||d.value)return;
 const id=a.value.id,label=a.value.filter_label||"",keys=T.value.size?Array.from(T.value):null;
 d.value=true;V.value="";
 try{
 const reply=await fetch(Sl+"?original_paths=1",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id,filter_label:label,keys})});
 if(!reply.ok||!reply.headers.get("Content-Type")?.includes("application/zip")){
 const err=await reply.json().catch(()=>({}));throw Error(err.error||"原始路径导出失败")}
 const url=URL.createObjectURL(await reply.blob()),el=document.createElement("a");
 el.href=url;el.download="原始路径-"+id.slice(0,8)+"-"+(keys?"所选"+keys.length:label?"当前分类":"全部分类")+".zip";
 document.body.appendChild(el);el.click();el.remove();setTimeout(()=>URL.revokeObjectURL(url),60000)
 }catch(err){V.value=err.message}finally{d.value=false}
}async function Gt(t){''')
code=change(code,'"导出所选",8,to),','''"导出所选",8,to),a.value.config.mode==="object"&&!_.reviewBatch?(s(),u("button",{key:"sourcePaths",class:"btn secondary",disabled:d.value||!!U.value,title:"每类一个 TXT，另附汇总 CSV。仅下载路径，不复制原图，不改变确认状态。",onClick:downloadOriginalPaths},o(T.value.size?"导出原始路径 · 所选 "+T.value.size:a.value.filter_label?"导出原始路径 · 当前分类":"导出原始路径 · 全部分类"),9,["disabled"])):r("",!0),''')
name="FrameScreen-Paths-"+hashlib.sha256(code.encode()).hexdigest()[:14]+".js"
Path(name).write_text(code)
Path('asset').write_text(name)
Path('index.html').write_text(change(Path('before/index.html').read_text(),old.name,name))
print(name)
