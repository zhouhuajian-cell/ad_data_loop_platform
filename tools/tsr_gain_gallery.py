"""Produce aligned comparison panels and lossless copies of selected original files."""
from tsr_gain_sources import *
from PIL import Image, ImageDraw, ImageFont
import shutil
def font(n,b=False):
    return ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-"+("Bold" if b else "Regular")+".ttc",n,index=2)
CODES=dict(Ban_Overtaking="禁止超车",Ban_NoEntry="禁止驶入",Ban_TurnLeft="禁止左转",Ban_TurnRight="禁止右转",Ban_Turn="禁止掉头",Ban_NoPass="禁止通行",max_speed="限速")
def name(code,num):
    return CODES[code]+(" "+str(num) if num and code=="max_speed" else "")
def crop(im,b,w,h):
    x,y,r,d=b
    scale=min(w/im.width,h/im.height)
    if scale>1:raise ValueError()
    left=min(max(0,round((x+r-w)/2)),im.width-w)
    top=min(max(0,round((y+d-h)/2)),im.height-h)
    return im.crop((left,top,left+w,top+h))
def resize(im,w,h):
    return im.resize((w,h),Image.Resampling.LANCZOS if hasattr(Image,"Resampling") else Image.LANCZOS)
def make():
    directory=Path("gallery")
    directory.mkdir(exist_ok=True)
    pairs=[]
    preview=["B157","B190","B275","A151","B206","B194"]
    panels={}
    for pref,folder in [("A",Path(".")),("B",Path("extra"))]:
        rawrows=read(folder/"sources.json")
        for x,y in zip((folder/"result.jsonl").read_text().splitlines(),(folder/"qc.jsonl").read_text().splitlines()):
            r=json.loads(x);q=json.loads(y)
            assert r["output_sha"]==q["output_sha"]
            if not q["accepted"]:continue
            key=pref+str(r["idx"])
            b=r["src_box"]
            label=name(r["source_code"],rawrows[r["idx"]]["number"])
            target=name(r["code"],r["number"])
            im1,im2=[Image.open(r[k]).convert("RGB") for k in ("original","path")]
            assert im1.size==im2.size
            size=int(max(164,2.5*max(b[2]-b[0],b[3]-b[1])))
            for im,side in ((im1,"before"),(im2,"after")):
                resize(crop(im,b,size,size),288,288).save(directory/(key+"-"+side+".jpg"),quality=94)
            pairs.append(dict(id=key,country=r["country"],original=label,target=target,score=q["conf"],iou=q["iou"],box=r["box"],source_sha=r["sha"],sim_sha=r["output_sha"],full=key in preview))
            if key not in preview:continue
            shutil.copyfile(r["original"],directory/(key+"-real.jpg"))
            shutil.copyfile(r["path"],directory/(key+"-sim.jpg"))
            height=290;wid=580
            panel=Image.new("RGB",(1200,354),"#f4f6f8")
            d=ImageDraw.Draw(panel)
            for col,(im,title) in enumerate(((im1,"原图  ·  "+label),(im2,"仿真  ·  "+target))):
                left=14+col*592
                d.text((left,7),title,font=font(23,True),fill="#1a3042" if not col else "#057867")
                zoom=max(.9,min(1.8,max(b[2]-b[0],b[3]-b[1])/117))
                panel.paste(resize(crop(im,b,int(wid*zoom),int(height*zoom)),wid,height),(left,51))
            panels[key]=panel
    assert len(panels)==6
    image=Image.new("RGB",(1200,1062),"white")
    for i,key in enumerate(preview[:3]):image.paste(panels[key],(0,354*i))
    image.save(directory/"comparison.jpg",quality=96,subsampling=0)
    pairs.sort(key=lambda v:preview.index(v["id"]) if v["full"] else 100)
    (directory/"pairs.json").write_text(json.dumps(pairs,ensure_ascii=False))
    print("gallery",len(pairs))
if __name__=="__main__":make()
