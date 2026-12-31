from pathlib import Path
import hashlib,sys,shutil
web=Path('/opt/ue5_synth/dashboard/v2')
entry=web/'index.html'
old='ClipFlow-Evalce5f73c79fdb.js'
src=(web/'assets'/old).read_bytes()
assert hashlib.sha256(src).hexdigest()=='ce5f73c79fdb7d76f17bd324861ec25cbfd0ae1ad2cfc4f702432050c36370e1'
s=src.decode()
def patch(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)
patch('let je,xe="",$=0;', '''let je,xe="",$=0;
const clipTotals=new Map();
function backgroundTotals(params,job,abort){
 const key=JSON.stringify([job.project,job.scope,params.get("dim")]);
 const apply=data=>{
   if(abort.aborted||k.value!==current||data.project!==job.project||data.scope!==job.scope)return;
   for(const field of ["jobs","quality","evidence_status","statuses","facets"])current[field]=data[field];
   current.totalsPending=false;
 };
 const current=k.value;
 const prev=clipTotals.get(key);
 if(prev?.data)apply(prev.data);
 if(prev?.pending){prev.pending.then(apply).catch(()=>{});return}
 if(prev&&Date.now()-prev.at<5000)return;
 const query=new URLSearchParams({project:job.project,scope:job.scope,dim:params.get("dim")||"time",page:"1"});
 const next={data:prev?.data,at:Date.now()};
 next.pending=fetch("/api/clip-flow?"+query,{priority:"low"}).then(res=>res.json()).then(data=>{
   if(!data.ok)throw Error(data.error);
   next.data=data;next.pending=null;
   apply(data);return data;
 }).catch(err=>{clipTotals.delete(key);if(!abort.aborted&&k.value===current)current.totalsError=true;throw err});
 next.pending.catch(()=>{});
 clipTotals.set(key,next);
}
''')
patch('all_dims:"1",scope:Le.value','all_dims:"1",view:"options",scope:Le.value')
patch('else f=await fetch("/api/clip-flow?"+r,{signal:e.signal});const w=await f.json();','''else f=await fetch("/api/clip-flow?"+r+"&view=cards",{signal:e.signal});
let w=await f.json();
if(!e.signal.aborted&&!w.ok&&(!B.value||$e.value))w=await(await fetch("/api/clip-flow?"+r,{signal:e.signal})).json();
''')
patch('k.value=w,F.value=w.project','''if(w.view==="cards"){w.totalsPending=true;w.statuses={};w.quality={};w.facets=[]}
k.value=w,F.value=w.project''')
patch('V(H.value),1e4))}catch(r)', 'V(H.value),1e4));if(w.view==="cards")backgroundTotals(r,w,e.signal)}catch(r)')
patch('s("small",Jn,"扫描完成 "', 's("small",Jn,k.value.totalsError?"统计暂不可用":k.value.totalsPending?"统计加载中…":"扫描完成 "')
name='ClipFlow-Speed'+hashlib.sha256(s.encode()).hexdigest()[:12]+'.js'
Path('candidate.mjs').write_text(s)
def swap(p,data):
    temp=p.with_name('.'+p.name+'.speed')
    assert not temp.exists() and not p.is_symlink()
    temp.write_bytes(data)
    temp.chmod(0o644)
    temp.replace(p)
before=Path('before.html')
if 'rollback' in sys.argv:
    assert entry.read_bytes()==before.read_bytes().replace(old.encode(),name.encode())
    swap(entry,before.read_bytes())
else:
    page=entry.read_bytes()
    assert hashlib.sha256(page).hexdigest()=='be8badb1864d8ae291b914155aad7d0b42ed049126429b2e44aadbba4045ec7f'
    assert page.count(old.encode())==1
    if not before.exists():before.write_bytes(page)
    if 'publish' in sys.argv:
        assert before.read_bytes()==page
        assert sys.argv[-1]==hashlib.sha256(s.encode()).hexdigest()
        swap(web/'assets'/name,s.encode())
        assert entry.read_bytes()==page
        swap(entry,page.replace(old.encode(),name.encode()))
print(name,hashlib.sha256(s.encode()).hexdigest())
