from pathlib import Path
import hashlib,os,sys,tempfile,urllib.request
base=Path('/opt/ue5_synth/dashboard/v2')
before='TaskCenter-Interval-f252ea787f2308.js'
index=base/'index.html'
assert base.resolve()==base and not index.is_symlink()
if 'deploy' not in sys.argv:
    data=index.read_bytes()
    assert data.count(before.encode())==1
    Path("progress-before.html").write_bytes(data)
    js=(base/"assets"/before).read_text()
    start=js.index('function Gt(n){')
    end=js.index('function H(n)',start)
    formatter="""function Gt(n){
const cfg=n.screen, saved=J.value[n.job],road=cfg.road_sampling||saved?.road,interval=saved?.interval||cfg.interval;
if(road)return "高速 "+road.highway+" 抽 1 · 城区 "+road.urban+" 抽 1";
if(interval){
 const unit={frame:"帧",s:"秒",min:"分钟",h:"小时"}[interval.unit];
 return unit&&Number.isSafeInteger(interval.value)&&interval.value>0?"每 "+interval.value+" "+unit+"取 1 帧":"抽帧配置异常";
}
if(!saved&&cfg.stride===1&&!cfg.per_second)return "等待读取实际配置";
return cfg.per_second?"每秒 1 帧":"每 "+cfg.stride+" 帧取 1 帧";
}"""
    formatter=formatter.replace('+"取 1 帧"','+" 取 1 帧"')
    js=js[:start]+formatter+js[end:]
    for a,b in [ ('function Qe(n){var i;', '''function hasTimeSampling(n){
const saved=J.value[n.job],spec=saved?.interval||n.screen?.interval;
return spec?spec.unit!=="frame":!!(n.screen&&n.screen.stride===1&&!n.screen.per_second&&!saved)
}
function Qe(n){var i;if(hasTimeSampling(n)&&n.state!=="done"){
 if(n.state==="queued"&&!n.done)return "等待执行";
 if(n.state==="running"&&!n.done)return "准备抽帧";
 return "已扫 "+Number(n.done||0).toLocaleString()+" 帧"
}'''),('t.frames>0&&["running","paused"].includes(t.state)','!hasTimeSampling(t)&&t.frames>0&&["running","paused"].includes(t.state)')]:
        assert js.count(a)==1
        js=js.replace(a,b)
    dest='TaskCenter-Interval-'+hashlib.sha256(js.encode()).hexdigest()[:14]+'.js'
    Path("progress.mjs").write_text(js)
    Path("progress-format.js").write_text(formatter+js[js.index("function hasTimeSampling"):js.index("function Xe(")])
    Path("progress-after.html").write_bytes(data.replace(before.encode(),dest.encode()))
    Path("progress_asset").write_text(dest)
    print(dest)
else:
    dest=Path("progress_asset").read_text()
    data=Path("progress-before.html").read_bytes()
    updated=Path("progress-after.html").read_bytes()
    assert index.read_bytes()==data
    code=Path("progress.mjs").read_bytes()
    assert hashlib.sha256(code).hexdigest()[:14] in dest
    with (base/"assets"/dest).open('xb') as f:f.write(code)
    def read(url):return urllib.request.urlopen("http://127.0.0.1:8010/v2/"+url,timeout=8).read()
    assert read("assets/"+dest)==code
    def swap(old,new):
        with tempfile.NamedTemporaryFile(dir=base,delete=False) as f:
            f.write(new);f.flush();os.fsync(f.fileno());os.fchmod(f.fileno(),0o644)
        assert index.read_bytes()==old
        os.replace(f.name,index)
    swap(data,updated)
    try:assert dest.encode() in read("")
    except Exception:
        swap(updated,data)
        raise
    print("active",dest)
