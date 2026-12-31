import sys,hashlib,subprocess,json,importlib.util
from pathlib import Path
root=Path('/opt/ue5_synth/dashboard/v2')
assets=root/'assets'
dest=root/'data-management'
cat=Path('/opt/ue5_releases/adloop-catalog-20261231')
main='index-Sim3b27bb96bf73be.js'
ware='WarehouseView-Mining5f05ba89a0c2.js'
def hashof(data):return hashlib.sha256(data).hexdigest()
def check(p,digest):
    assert hashof(p.read_bytes())==digest,p
    return p.read_text()
def put(p,b):
    tmp=p.with_name('.'+p.name+'.center')
    assert not tmp.exists() and not p.is_symlink()
    tmp.write_bytes(b)
    tmp.chmod(0o644)
    tmp.replace(p)
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def emit(name,s,ext='js'):
    b=s.encode()
    filename=name+'-'+hashof(b)[:14]+'.'+ext
    p=assets/filename
    if not p.exists():put(p,b)
    else:assert p.read_bytes()==b
    return filename
for p in (assets,dest,cat,Path.cwd()):
    assert subprocess.check_output(['findmnt','-T',str(p),'-no','FSTYPE']).strip()==b'ext4'
entry=root/'index.html'
old=Path('before-entry.html')
publisher=cat/'publish.py'
if 'rollback' in sys.argv:
    assert entry.read_bytes()==Path('entry.html').read_bytes()
    assert publisher.read_bytes()==Path('publish.py').read_bytes()
    put(publisher,Path('before-publish.py').read_bytes())
    subprocess.run(['python3','-B',str(publisher)],check=True)
    put(entry,old.read_bytes())
    sys.exit()
html=check(entry,'ee15f914bf4993e722a5c75c90ca97230225b4b03df4c350692521988b4375af')
check(publisher,'37ca255eba559fb40a3b0b56915d122b85b4ed884088ce83c715cbf361dbf322')
for src,out in [(entry,old),(publisher,Path('before-publish.py'))]:
    if not out.exists():out.write_bytes(src.read_bytes())
    assert out.read_bytes()==src.read_bytes()
import publish
publish.base=cat
publish.publish()
css=emit('Center',Path('center.css').read_text(),'css')
mod=emit('Catalog',Path('center.js').read_text()+'''
export const CenterNav={props:["tab","go","sub"],setup(p){
 return ()=>{
 const current=groups.find(([a,,b])=>p.tab===a||p.tab===b)
 const btn=(id,name,on)=>el("button",{type:"button",key:id,class:on?"active":"",onClick:()=>p.go(id)},name)
 if(p.sub)return current?.[2]?node("div","dc-sub",[current[0],current[2]].map(id=>btn(id,subs[id],p.tab===id))):null
 return node("div","tabs dc-tabs",groups.map(g=>btn(g[0],g[1],g===current)))
 }
}}
''')
app=check(assets/main,'3b27bb96bf73be2fec284d01fcd6aa1db2dcf2839c0053bfd4f516ba7be23bb0')
app=once(app,'label:"数据仓库"','label:"数据中心"')
app=once(app,'function cr(){for(const e of[yf,vf,Or(ta)])bf(e,()=>{}).catch(()=>{})}','function cr(){}')
appname=emit('index-Center',app)
s=check(assets/ware,'5f05ba89a0c271c5d80a8fbbaf6904676a6c9561b7c3e8dbc838ed921ac695ae')
s='import {Catalog,CenterNav,valid} from "./'+mod+'";'+s
s=once(s,'m=d("real")','m=d("overview"),revision=d(0)')
s=once(s,'async function le(l=!1){','async function le(l=!1){if(l)revision.value++;')
a=s.index('return be(m,')
b=s.index('Fe(()=>{T++',a)
s=s[:a]+'''function go(id){
 if(id.startsWith("/"))return b.push(id)
 const query={...J.query,tab:id};b.replace({path:"/warehouse",query})
}
function route(tab){
 if(tab==="datasets"){b.replace({path:"/tasks",query:{output:"1"}});return}
 const id=valid(tab)?tab:J.query.project?"real":"overview"
 if(m.value!==id)m.value=id;else le()
}
return be(m,()=>void le()),be(()=>J.query.tab,route),Ne(()=>route(J.query.tab)),'''+s[b:]
s=once(s,'"数据仓库"','"数据中心"')
a=s.index('e("div",Xe,[')
b=s.index(']),m.value!=="tags"',a)
s=s[:a]+'(i(),Ve(CenterNav,{tab:m.value,go},null,8,["tab"]))'+s[b:]
s=once(s,'m.value==="tags"?(i(),Ve(q(fe)', '''(i(),Ve(CenterNav,{tab:m.value,go,sub:true},null,8,["tab"])),
 !["real","sim","tags"].includes(m.value)?(i(),Ve(Catalog,{key:"catalog",tab:m.value,revision:revision.value,go},null,8,["tab","revision"])):m.value==="tags"?(i(),Ve(q(fe)''')
s=s.replace('全平台已索引原始帧','挖掘项目资产记录').replace('全平台已完成挖掘帧','已完成挖掘池帧次').replace(' 个区域项目',' 个项目 · 按资产记录计').replace(' 个挖掘池',' 个挖掘池 · 未跨池去重')
whname=emit('Warehouse-Center',s)
html=once(html,'<script defer src="/v2/data-management/nav-v1.js"></script>','')
html=once(html,'</head>','<link rel="stylesheet" href="/v2/assets/'+css+'"></head>')
html=html.replace(main,appname).replace(ware,whname)
html=once(html,'{"imports": {','{"imports": {"/v2/assets/'+main+'":"/v2/assets/'+appname+'",')
preview=once(html,'<div id="app"></div>','<div id="app"></div><script>history.replaceState(null,"","/v2/warehouse")</script>')
if 'publish' in sys.argv:
    assert Path('entry.html').read_text()==html
    assert sys.argv[-1]==hashof(html.encode())
    put(publisher,Path('publish.py').read_bytes())
    put(entry,html.encode())
    put(dest/'index.html',b'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=/v2/warehouse?tab=assets"><a href="/v2/warehouse?tab=assets">Data Center</a>')
else:
    put(root/'center-preview-1231.html',preview.encode())
    Path('entry.html').write_text(html)
print(hashof(html.encode()),whname,mod,appname,css)
