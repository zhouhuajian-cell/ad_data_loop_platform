from pathlib import Path
import hashlib,shutil
def change(s,x,y):
    assert s.count(x)==1,(x,s.count(x))
    return s.replace(x,y)
p=Path("before/server.py")
s=change(p.read_text(),'                    unified_tasks.extend(frame_screen.task_rows())','''                    unified_tasks.extend(frame_screen.task_rows())
                    import eu5_visual_tasks
                    unified_tasks.extend(eu5_visual_tasks.task_rows())''')
Path("server.py").write_text(s)
shutil.copymode(p,"server.py")
old=next(Path('before').glob('TaskCenter*.js'))
js=old.read_text()
for a,b in [('function registryModule(task) {','function registryModule(task) {if(task.visualIndex)return "视觉索引";'),
 ('function registryVersion(task) {','function registryVersion(task) {if(task.visualIndex)return "SigLIP · SQ8 v2";'),
 ('function Qe(n){','function Qe(n){if(n.visualIndex)return n.state==="queued"?"队列第 "+n.visualIndex.position+" 位":"已登记 "+n.visualIndex.registered.toLocaleString()+" 帧";'),
 ('function Xe(n){','function Xe(n){if(n.visualIndex)return n.state==="queued"?"—":n.visualIndex.ready.toLocaleString()+" 向量";'),
 ('function nt(n){','function nt(n){if(n.visualIndex&&!n.visualIndex.started)return "—";'),
 ('disabled:B.value||t.state==="running"||!t.sceneTask','disabled:!!t.visualIndex||B.value||t.state==="running"||!t.sceneTask'),
 ('[t.sceneTask||t.screen?(l(),u("div",Qn,','[t.visualIndex?(l(),u("button",{key:"indexDetail",class:"btn secondary",onClick:()=>_e(t)},"索引明细",8,["onClick"])):t.sceneTask||t.screen?(l(),u("div",Qn,'),
 ('function _e(n){Y(),','''function _e(n){if(n.visualIndex){
 const j=n.visualIndex;
 window.alert([n.displayName,"欧洲 2M 前视全帧 · 第 "+j.position+" / 5 国",n.source,"状态 "+({scanning:"登记和编码中",encoding:"等待编码",queued:"排队中",done:"完成",done_with_errors:"存在待重试帧"}[j.status]||j.status),
 "已登记 "+j.registered+" 帧，已有向量 "+j.ready+"，其中复用 "+j.reused+"，待编码 "+j.pending+"，待重试 "+j.retry,
 "已登记分段 "+j.segments+"，登记帧数不是全库总量",
 j.reason==="foreground task"?"等待前台挖掘任务":n.state==="paused"?"心跳延迟，需要检查服务":"",
 j.started?"开始 "+j.started:"尚未启动","任务 "+n.job].filter(Boolean).join("\\n"));return}Y(),''')]:
    js=change(js,a,b)
name='TaskCenter-VisualIndex-'+hashlib.sha256(js.encode()).hexdigest()[:14]+'.js'
Path(name).write_text(js)
Path("asset").write_text(name)
Path("index.html").write_text(change(Path("before/index.html").read_text(),old.name,name))
print(name)
