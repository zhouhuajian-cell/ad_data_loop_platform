from pathlib import Path
import os,hashlib,tempfile,sys,urllib.request
web=Path("/opt/ue5_synth/dashboard/v2")
assert web.resolve()==web
idx=web/"index.html"
job=Path("road-job.id").read_text()
orig=Path("new.id").read_text()
assert job=="3d2f185c949c4ea8ad69532dc166a2a1" and orig=="c3bb7a45c16c4614bb775251f845072c"
def fetch(path):
    return urllib.request.urlopen("http://localhost:8010/v2/"+path,timeout=8).read()
if "publish" not in sys.argv:
    s=idx.read_text()
    Path("before-run.html").write_text(s)
    for kind,v in [("TaskCenter","t.job"),("FrameScreen","a.value.id")]:
        old=Path(kind+".name").read_text()
        src=(web/"assets"/old).read_text()
        match=v+'==="'+orig+'"'
        assert src.count(match)==1 and s.count(old)==1
        code=src.replace(match,'('+match+'||'+v+'==="'+job+'")').replace('道路分类 · 全部 71 张','道路分类 · 57 张道路')
        name=kind+"-RoadTypes-"+hashlib.sha256(code.encode()).hexdigest()[:14]+".js"
        Path(kind+"-road.mjs").write_text(code)
        Path(kind+"-road.name").write_text(name)
        s=s.replace(old,name)
    Path("after-run.html").write_text(s)
else:
    before=Path("before-run.html").read_bytes()
    after=Path("after-run.html").read_bytes()
    assert idx.read_bytes()==before
    for kind in ["TaskCenter","FrameScreen"]:
        name=Path(kind+"-road.name").read_text()
        content=Path(kind+"-road.mjs").read_bytes()
        assert hashlib.sha256(content).hexdigest()[:14] in name
        with (web/"assets"/name).open("xb") as f:f.write(content)
        assert fetch("assets/"+name)==content
    for dest,content in [(web/"es-roads-c3bb7a45/road-types.json",Path("road-types.json").read_bytes()),
                         (web/"es-roads-c3bb7a45/index.html",Path("road_gallery.html").read_bytes()),
                         (idx,after)]:
        assert dest.resolve()==dest and (dest!=idx or idx.read_bytes()==before)
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as tmp:
            tmp.write(content);tmp.flush();os.fsync(tmp.fileno());os.fchmod(tmp.fileno(),0o644)
        os.replace(tmp.name,dest)
        assert fetch(str(dest.relative_to(web)))==content
    print("published",job)
