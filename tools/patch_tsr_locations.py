"""Preserve the pinned console module, add full-frame fit and per-target comparisons."""
from pathlib import Path
import hashlib,sys
def build(source,out):
    ui=Path(__file__).resolve().parents[1]/"frontend/src"
    raw=source.read_bytes()
    assert hashlib.sha256(raw).hexdigest() in {"3f023370e0b6109a28b6db6abcdf801c1e7d0c32d31072cbc9d09ef6619be394","6bd25efd819b1d9caa66165577e0c69c5f8a4ab83704829435e5177cdf29f1eb"}
    s=raw.decode()
    helper=(ui/"tsrLocations.js").read_text(encoding="utf8").replace("export function","function")
    s=helper+"\n"+s
    def replace(old,new,count=1):
        nonlocal s
        assert s.count(old)==count,(old,s.count(old))
        s=s.replace(old,new)
    replace('["viewer-grid play-fit-grid",{single:', '["viewer-grid play-fit-grid",{"tsr-locations":p.value==="TSR","fit-entire":fitEntire.value,single:')
    replace('Ye.value,{aspectRatio:', 'Ye.value,signArea(r.value),{aspectRatio:',2)
    replace('key:"ro"+n,class:"bbox real"','key:"ro"+n,"data-caption":signCaption(r.value,l,n,"原图").text,class:w(["bbox real",{"tag-left":signCaption(r.value,l,n,"原图").left}])')
    replace('key:"so"+n,class:w(["bbox",','key:"so"+n,"data-caption":signCaption(r.value,l,n,"仿真").text,class:w(["bbox",{"tag-left":signCaption(r.value,l,n,"仿真").left},')
    replace('||"target"),1)],4)','||"target"),1)],6)')
    for key in ("ro","so"):
        i=s.index('key:"'+key+'"+n,"data-caption"')
        j=s.index('],6))),128)',i)
        s=s[:j]+'],14,["data-caption"]'+s[j+3:]
    replace("Me=d(!1),B=d(null)","Me=d(!1),fitEntire=d(!1),B=d(null)")
    start=s.index("function ut(){var t,e,s;Re.value")
    end=s.index("function rt()",start)
    s=s[:start]+"function ut(){return viewerScreen(Re.value,Me)}"+s[end:]
    replace("function vt(t){var s;",'function vt(t){if(t.key==="Escape"&&!document.fullscreenElement)Me.value=false;var s;')
    button='a("button",{type:"button",class:"btn sm ghost",title:"全屏查看 (F)",onClick:ut}'
    replace(button,'p.value==="TSR"&&S.value==="side"?(i(),u("button",{key:9,type:"button",class:"btn sm ghost",onClick:()=>fitEntire.value=!fitEntire.value},v(fitEntire.value?"铺满":"整图"),1)):f("",!0),'+button)
    replace("fitEntire=d(!1),B=", 'fitEntire=d(!1),fullBoxes=d(!1),photoMode=D(()=>Me.value&&p.value==="TSR"&&k.value==="compare"),B=')
    replace('function ut(){return viewerScreen','function ut(){fullBoxes.value=false;return viewerScreen')
    replace('function vt(t){if(t.key','function vt(t){if(photoMode.value&&t.key.toLowerCase()==="b"){fullBoxes.value=!fullBoxes.value;return}if(t.key')
    replace('S.value==="split"?(i(),u("figure",oa','!photoMode.value&&S.value==="split"?(i(),u("figure",oa')
    replace('single:S.value!=="side"', 'single:!photoMode.value&&S.value!=="side"')
    replace('S.value!=="sim"?','photoMode.value||S.value!=="sim"?')
    replace('S.value!=="orig"?','photoMode.value||S.value!=="orig"?')
    replace('j.value&&p.value==="TSR"', '(photoMode.value?fullBoxes.value:j.value)&&p.value==="TSR"',3)
    replace('G.value?(i(),u("canvas"', '!photoMode.value&&G.value?(i(),u("canvas"')
    out.write_bytes(s.encode())

if __name__=="__main__":build(*map(Path,sys.argv[1:]))
