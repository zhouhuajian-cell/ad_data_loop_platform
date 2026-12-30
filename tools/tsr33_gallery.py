"""Local comparison page for all successes and failures. Equal, unclipped crop windows."""
import json,sys,hashlib
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from tsr33_run import rows
from collections import Counter

def collect(shape):
    def read(root,name):
        return {r["output_sha"]:r for r in rows(Path(root)/shape/(name+".jsonl"))}
    q,s=read(".","qc"),read(".","semantic")
    oq,os=read("prev","qc"),read("prev","semantic")
    cases=rows(shape+"/result.jsonl")
    assert len(q)==len(s)==len(oq)==len(os)==len(cases)
    def status(a,b,r):
        if not a["accepted"]:return "定位或像素未通过"
        if a["qc3_class_id"]!=(2 if shape=="triangle" else int(r["code"]!="max_speed")):return "大类不符"
        return {"support":"通过","uncertain":"拒识或未覆盖","conflict":"语义冲突"}[b["decision"]]
    for r in cases:
        old,key=r["v32_sha"],r["output_sha"]
        before=status(oq[old],os[old],r)
        after=status(q[key],s[key],r)
        yield dict(idx=r["idx"],shape=shape,code=r["code"],cc=r["country"],before=before,after=after,
                   iou=round(q[key]["iou"],3),reason=s[key]["reason"],target=r["number"],
                   change=("新增通过" if after=="通过" else "失去通过") if (after=="通过")!=(before=="通过") else "其余"),r

def sheet(r):
    a,b,c,d=r["src_box"]
    radius=round(1.23*max(c-a,d-b))
    result=Image.new("RGB",(930,356),"#f4f7fb")
    font=ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",17)
    draw=ImageDraw.Draw(result)
    for i,(field,label) in enumerate([("original","实采原图"),("v32_path","V3.2"),("path","V3.3")]):
        with Image.open(r[field]) as im:
            x=min(max(0,round((a+c)/2)-radius),im.width-2*radius)
            y=min(max(0,round((b+d)/2)-radius),im.height-2*radius)
            tile=im.crop((x,y,x+2*radius,y+2*radius)).resize((300,300),Image.Resampling.BICUBIC)
            result.paste(tile,(9+306*i,47))
            draw.text((12+306*i,10),label,font=font,fill="#00685f" if i==2 else "#153651")
    draw.text((298,10),r["idx"],anchor="ra",font=font,fill="#49627d")
    return result

if __name__=="__main__":
    out=Path("gallery")
    out.mkdir(exist_ok=True)
    records=[]
    for shape in ("triangle","circle"):
        cases=list(collect(shape))
        print(shape,Counter(r["after"] for r,_ in cases),Counter(r["change"] for r,_ in cases))
        for rec,r in cases:
            records.append(rec)
            dest=out/(r["idx"]+".png")
            if not dest.exists():sheet(r).save(dest,compress_level=2)
    records.sort(key=lambda r:({"A50":0,"T123799":1}.get(r["idx"],2),r["idx"]))
    assert len(set(r["idx"] for r in records))==len(records)==488
    with Image.new("RGB",(930,712)) as img:
        for i,r in enumerate(records[:2]):img.paste(Image.open(out/(r["idx"]+".png")),(0,356*i))
        img.save(out/"compare.png")
    page=Path("tsr33_gallery.html").read_text()
    (out/"index.html").write_text(page.replace("/*CASES*/",json.dumps(records,ensure_ascii=False)))
