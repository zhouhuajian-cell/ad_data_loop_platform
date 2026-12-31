from pathlib import Path
import hashlib
P=Path('/opt/ue5_synth/dashboard')
def source(name,digest):
    b=(P/name).read_bytes()
    assert hashlib.sha256(b).hexdigest()==digest,name
    return b.decode()
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
s=source('frame_results.py','8e3066fa4d5a3f3358e142461e539767b39aa8b3183adaa418be42cffd03bdbc')
a=s.index('    rows=screen.load')
b=s.index('    start=',a)
c=s.index('    approved=',b)
e=s.index('def endpoint',c)
fast=s[s.index('def detail'):a]+'''    try:
        import frame_speed
        batch=frame_speed.page(screen,d,page,label,order,state,_prepare)
    except Exception:
        batch=None
    if batch is None:
        return detail(screen,d,page,label,order)
'''+s[c:e].replace('items[start:start+15]','batch')
s=s[:e]+'def _prepare(screen,d,label,order,state):\n'+s[a:b]+'    return items\n\n'+fast.replace('def detail(','def fast_detail(')+s[e:]
s=replace(s,"def _prepare(screen,d,label,order,state):\n    rows=screen.load(d/\"rows.json\")",'''def _prepare(screen,d,label,order,state):
    import frame_speed
    original=(d/"rows.json").stat()
    rows=screen.load(d/"rows.json")
    if rows:frame_speed.locate(d,rows[0]["sha256"],rows,original)''')
s=replace(s,'job=detail(screen,d,query','job=fast_detail(screen,d,query')
Path('frame_results.py').write_text(s)
s=source('server.py','39556fdb2dc78a3982a844e9aa133a1ba3d943c70226997435536b5916790c17')
a='            return frame_screen.endpoint(self,q,False)'
s=replace(s,a,'''            if set(q)=={"id","image","thumb"}:
                import frame_speed
                if frame_speed.serve(self,frame_screen,q):return
'''+a)
Path('server.py').write_text(s)
s=source('v2/assets/FrameScreen-CN35.js','d1ab66b190ab402ab2adb78bc53e9358c76d637e4b5c97e4b7c9cd74e8e8e441')
s=replace(s,'fetch(x,{signal:E,cache:"no-store"})','fetch(x,{signal:E,cache:x.includes("&thumb=1")?"default":"no-store",priority:Y.size>15&&Array.from(Y).indexOf(x)>=15?"low":"high"})')
s=replace(s,'of(t==null?void 0:t.next_images)||[]','of((t==null?void 0:t.next_images)||[]).slice(0,15)')
s=replace(s,'if(fe.size>=4)break;!L.has(x)','if(fe.size>=4||Y.size>15&&Array.from(Y).indexOf(x)>=15&&fe.size>=2)break;!L.has(x)')
Path('FrameScreen-Speed1.js').write_text(s)
s=source('v2/index.html','134e8ee2058de6816f492738421fd19c1e7489ba0722d6e37e78daf3f6984f09')
Path('index.html').write_text(replace(s,'FrameScreen-CN35.js','FrameScreen-Speed1.js'))
for f in ('frame_results.py','server.py','frame_speed.py'):compile(Path(f).read_text(),f,'exec')
