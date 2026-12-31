from pathlib import Path
import hashlib
import shutil
root=Path("before")
def patch(name,changes):
    s=(root/name).read_text()
    for a,b in changes:
        assert s.count(a)==1,(a,s.count(a))
        s=s.replace(a,b)
    (Path(name)).write_text(s)
    shutil.copymode(root/name,name)

route="""        if {body}.get("action")=="search" and "interval" in {body}:
            import importlib.util
            spec=importlib.util.spec_from_file_location("frame_time",launcher.with_name("frame_time.py"))
            timer=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(timer)
            return {result}
"""
patch("bump_review_dispatch.py",[("        screen.PYTHON=str(launcher)\n","        screen.PYTHON=str(launcher)\n"+route.format(body="body",result="timer.submit(screen,body)"))])
patch("scene_panel.py",[("        frame_screen.PYTHON=str(launcher)\n","        frame_screen.PYTHON=str(launcher)\n"+route.format(body="request",result='dict(ok=True,job=timer.submit(frame_screen,request))'))])
patch("mining_queue.py",[('    if cfg.get("mode")!="object":\n        os.execv(PYTHON,args)\n    if cfg.get("road_sampling"):', '''    if "interval" in cfg:
        args.insert(1,str(Path(__file__).resolve().with_name("frame_time.py")))
    if cfg.get("mode")!="object":
        os.execv(PYTHON,args)
    if "interval" in cfg:
        if cfg.get("road_sampling"):raise ValueError("conflicting sample modes")
    elif cfg.get("road_sampling"):''')])
patch("FrameScreen-Speed1.js",[
 ('Te=f("second"),Ke=f(10)','Te=f("second"),Ke=f(10),sampleUnit=f("frame"),unitLabels={frame:"帧",s:"秒",min:"分钟",h:"小时"}'),
 ('Number.isInteger(Ke.value)&&Ke.value>=1&&Ke.value<=1e3','Number.isSafeInteger(Ke.value)&&Ke.value>=1'),
 ('间隔请输入 1 至 1000 的整数','间隔请输入正整数'),
 ('自定义帧间隔','自定义间隔'),
 ('"依次取第 1、"+(1+Ke.value)','sampleUnit.value!=="frame"?"每 "+Ke.value+" "+unitLabels[sampleUnit.value]+" 取 1 帧。每个目录从首帧计时；图片需有拍摄时间，视频按播放时间连续抽取":"依次取第 1、"+(1+Ke.value)'),
 ('min:"1",max:"1000",required:""','min:"1",step:"1",required:""'),
 ('e[113]||(e[113]=k(" 帧取 1 帧",-1))','O(n("select",{"aria-label":"抽帧间隔单位",style:"width:78px;min-width:78px","onUpdate:modelValue":v=>sampleUnit.value=v},[n("option",{value:"frame"},"帧"),n("option",{value:"s"},"秒"),n("option",{value:"min"},"分钟"),n("option",{value:"h"},"小时")],512),[[pl,sampleUnit.value]]),k(" 取 1 帧")'),
 ('stride:Te.value==="all"?1:Te.value==="second"?10:Ke.value','stride:Te.value==="second"?10:Te.value==="interval"&&sampleUnit.value==="frame"?Ke.value:1,...(Te.value==="interval"&&(sampleUnit.value!=="frame"||Ke.value>1000)?{interval:{unit:sampleUnit.value,value:Ke.value}}:{})'),
 ('a.value.config.road_sampling?"按道路类型抽帧":','a.value.config.interval?"每 "+a.value.config.interval.value+" "+unitLabels[a.value.config.interval.unit]+" 取 1 帧":a.value.config.road_sampling?"按道路类型抽帧":')
])
name="FrameScreen-Time"+hashlib.sha256(Path("FrameScreen-Speed1.js").read_bytes()).hexdigest()[:12]+".js"
Path("FrameScreen-Speed1.js").replace(name)
Path("asset").write_text(name)
patch("index.html",[("FrameScreen-Speed1.js",name)])
print(name)
