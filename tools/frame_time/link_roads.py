from pathlib import Path
import json,hashlib,tempfile,os,urllib.request,sys,shutil
P=Path("/opt/ue5_synth/dashboard/v2")
assert P.resolve()==P
job=Path("new.id").read_text()
assert job=="c3bb7a45c16c4614bb775251f845072c"
url="/v2/es-roads-"+job[:8]+"/index.html"
index=P/"index.html"
if "publish" not in sys.argv:
    raw=index.read_text()
    Path("before-roads.html").write_text(raw)
    for old,token,insert,kind in [
     ("TaskCenter-Interval-a70bc8cb2e1db9.js",'9,Xn),t.sceneTask?',f'9,Xn),t.job==="{job}"?s("a",{{class:"btn secondary",style:"white-space:nowrap",href:"{url}",target:"_blank",rel:"noopener"}},"道路分类"):d("",!0),t.sceneTask?',"TaskCenter"),
     ("FrameScreen-Timea29d4bab6f15.js",'n("button",{{class:"btn sm secondary",type:"button",onClick:e[53]'.replace("{{","{"),f'a.value.id==="{job}"?n("a",{{class:"btn sm secondary",href:"{url}",target:"_blank",rel:"noopener"}},"道路分类 · 全部 71 张"):r("",!0),n("button",{{class:"btn sm secondary",type:"button",onClick:e[53]',"FrameScreen")]:
        src=(P/"assets"/old).read_text()
        assert src.count(token)==1 and raw.count(old)==1,(old,src.count(token),raw.count(old))
        code=src.replace(token,insert)
        name=kind+"-Roads-"+hashlib.sha256(code.encode()).hexdigest()[:14]+".js"
        Path(kind+".mjs").write_text(code)
        Path(kind+".name").write_text(name)
        raw=raw.replace(old,name)
    Path("after-roads.html").write_text(raw)
else:
    src=Path("before-roads.html").read_bytes()
    dst=Path("after-roads.html").read_bytes()
    assert index.read_bytes()==src
    def fetch(x):return urllib.request.urlopen("http://127.0.0.1:8010"+x,timeout=8).read()
    folder=P/("es-roads-"+job[:8])
    folder.mkdir(exist_ok=False)
    for filename in ["classes.json","index.html"]+["%02d.jpg"%i for i in range(1,72)]:
        shutil.copyfile("roads/"+filename,folder/filename)
    assert fetch(url)==Path("roads/index.html").read_bytes()
    assert len(json.loads(fetch(url.replace("index.html","classes.json"))))==71
    for kind in ("TaskCenter","FrameScreen"):
        name=Path(kind+".name").read_text()
        code=Path(kind+".mjs").read_bytes()
        assert hashlib.sha256(code).hexdigest()[:14] in name
        with (P/"assets"/name).open("xb") as f:f.write(code)
        assert fetch("/v2/assets/"+name)==code
    def swap(a,b):
        with tempfile.NamedTemporaryFile(dir=P,delete=False) as f:
            f.write(b);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),0o644)
        assert index.read_bytes()==a
        os.replace(f.name,index)
    swap(src,dst)
    try:assert fetch("/v2/")==dst
    except Exception:
        swap(dst,src)
        raise
    print(url)
