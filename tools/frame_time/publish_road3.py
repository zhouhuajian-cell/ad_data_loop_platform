from pathlib import Path
import os,hashlib,tempfile,sys,urllib.request
web=Path("/opt/ue5_synth/dashboard/v2")
assert web.resolve()==web
idx=web/"index.html"
job=Path("road3.id").read_text()
orig=Path("new.id").read_text()
assert job=="c43c8846419f4ca5b252e4820cdc1ffd" and orig=="c3bb7a45c16c4614bb775251f845072c"
def fetch(path):
    return urllib.request.urlopen("http://localhost:8010/v2/"+path,timeout=8).read()
if "publish" not in sys.argv:
    s=idx.read_text()
    Path("before-road3.html").write_text(s)
    for kind,v in [("TaskCenter","t.job"),("FrameScreen","a.value.id")]:
        old=Path(kind+".name").read_text()
        src=(web/"assets"/old).read_text()
        match=v+'==="'+orig+'"'
        assert src.count(match)==1 and s.count(old)==1
        code=src.replace(orig,job).replace('es-roads-c3bb7a45','es-roads-c43c8846').replace('道路分类 · 全部 71 张','道路分类 · 57 张道路')
        name=kind+"-RoadTypes-"+hashlib.sha256(code.encode()).hexdigest()[:14]+".js"
        Path(kind+"-road3.mjs").write_text(code)
        Path(kind+"-road3.name").write_text(name)
        s=s.replace(old,name)
    Path("after-road3.html").write_text(s)
else:
    before=Path("before-road3.html").read_bytes()
    after=Path("after-road3.html").read_bytes()
    assert idx.read_bytes()==before
    for kind in ["TaskCenter","FrameScreen"]:
        name=Path(kind+"-road3.name").read_text()
        content=Path(kind+"-road3.mjs").read_bytes()
        assert hashlib.sha256(content).hexdigest()[:14] in name
        with (web/"assets"/name).open("xb") as f:f.write(content)
        assert fetch("assets/"+name)==content
    out=web/"es-roads-c43c8846"
    out.mkdir()
    for n in range(1,72):
        path="%02d.jpg"%n
        os.link(web/"es-roads-c3bb7a45"/path,out/path)
    for dest,content in [(out/"road-types.json",Path("result-road3.json").read_bytes()),
                         (out/"index.html",Path("results.html").read_bytes()),
                         (idx,after)]:
        assert dest.resolve()==dest and (dest!=idx or idx.read_bytes()==before)
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as tmp:
            tmp.write(content);tmp.flush();os.fsync(tmp.fileno());os.fchmod(tmp.fileno(),0o644)
        os.replace(tmp.name,dest)
        assert fetch(str(dest.relative_to(web)))==content
    print("published",job)
