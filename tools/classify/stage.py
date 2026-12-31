from pathlib import Path
import hashlib,shutil
base=Path.cwd()
assert base==Path('/opt/ue5_releases/frame-classify-20261231')
prev=base/"before"
index=(prev/"index.html").read_text()
def sub(src,a,b):
    assert src.count(a)==1,(a,src.count(a))
    return src.replace(a,b)
def write(old,src,prefix):
    global index
    key=prefix+"-Classification-"+hashlib.sha256(src.encode()).hexdigest()[:14]+".js"
    (base/key).write_bytes(src.encode())
    index=sub(index,old.name,key)
    Path(prefix+".asset").write_text(key)

old=next(prev.glob("DataCleaningView-*.js"))
s=old.read_text()
s=sub(s,'active:!t.value','active:!t.value&&c.query.tab!=="classify"')
s=sub(s,'n=>t.value&&o(i).push','n=>(t.value||c.query.tab==="classify")&&o(i).push')
s=sub(s,'"指定物体挖掘",2),','''"指定物体挖掘",2),a("button",{class:d({active:c.query.tab==="classify"}),onClick:()=>o(i).push("/cleaning?tab=classify")},"分类挖掘",2),''')
s=sub(s,']),t.value?(l(),p(C,', ''']),c.query.tab==="classify"?(l(),p("iframe",{key:"classify"+(c.query.id||""),title:"分类挖掘",style:"display:block;width:100%;height:calc(100vh - 145px);min-height:540px;border:0;flex:1",src:"/v2/classification/index.html"+(c.query.id?"?id="+encodeURIComponent(c.query.id):"")},null,8,["src"])):t.value?(l(),p(C,''')
write(old,s,"DataCleaning")
old=next(prev.glob("TaskCenter-*.js"))
s=old.read_text()
s=sub(s,'function ue(n){if(n.sceneTask)', '''function ue(n){if(n.screen?.policy==="classification-v1"){se.push({path:"/cleaning",query:{tab:"classify",id:n.job}});return}if(n.sceneTask)''')
s=sub(s,'function registryModule(task) {','function registryModule(task) {if(task.screen?.policy==="classification-v1")return "分类挖掘";')
s=sub(s,'onClick:c=>je(t,"pause")},"暂停"','onClick:c=>je(t,t.screen?.policy==="classification-v1"?"stop":"pause")},t.screen?.policy==="classification-v1"?"停止":"暂停"')
s=sub(s,'function Qe(n){var i;','function Qe(n){var i;if(n.screen?.policy==="classification-v1"&&n.frames>0)return n.done+" / "+n.frames+" 帧";')
write(old,s,"TaskCenter")
srv=(prev/"server.py").read_text()
key='        if u.path == "/api/frame-screen":'
assert srv.count(key)==2
srv=srv.replace(key,'''        if u.path == "/api/classification":
            if TOOLS_DIR not in sys.path:sys.path.insert(0,TOOLS_DIR)
            import frame_screen
            if "/opt/ue5_releases/frame-classify-20261231" not in sys.path:sys.path.append("/opt/ue5_releases/frame-classify-20261231")
            import classification_api
            return classification_api.endpoint(self,frame_screen,q)
'''+key)
Path("server.py").write_text(srv)
shutil.copymode(prev/"server.py","server.py")
Path("index-panel.html").write_text(index)
print("staged",len(srv))
