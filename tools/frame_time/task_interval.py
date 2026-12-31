from pathlib import Path
import hashlib,os,sys,tempfile,urllib.request
base=Path('/opt/ue5_synth/dashboard/v2')
before='TaskCenter-Progress-81d7f469a80289.js'
index=base/'index.html'
assert base.resolve()==base and not index.is_symlink()
if 'deploy' not in sys.argv:
    data=index.read_bytes()
    assert data.count(before.encode())==1
    Path("index-before.html").write_bytes(data)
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
    for a,b in [('((e=n.screen)==null?void 0:e.mode)==="object"&&(["running","failed"]','["object","image"].includes((e=n.screen)==null?void 0:e.mode)&&(["running","failed"]'),('fetch("/api/frame-screen?mode=object"','fetch("/api/frame-screen"'),('road:e.config.road_sampling,','road:e.config.road_sampling,interval:e.config.interval,')]:
        assert js.count(a)==1
        js=js.replace(a,b)
    dest='TaskCenter-Interval-'+hashlib.sha256(js.encode()).hexdigest()[:14]+'.js'
    Path("interval.mjs").write_text(js)
    Path("formatter.js").write_text(formatter)
    Path("index-after.html").write_bytes(data.replace(before.encode(),dest.encode()))
    Path("new_asset").write_text(dest)
    print(dest)
else:
    dest=Path("new_asset").read_text()
    data=Path("index-before.html").read_bytes()
    updated=Path("index-after.html").read_bytes()
    assert index.read_bytes()==data
    code=Path("interval.mjs").read_bytes()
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
