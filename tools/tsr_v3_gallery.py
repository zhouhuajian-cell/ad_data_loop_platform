"""Local three-way viewer. Sources and generated frames remain on private disks."""
from pathlib import Path
import json,base64,io,hashlib,csv,shutil
from PIL import Image,ImageDraw,ImageFont
def read(p):return [json.loads(x) for x in Path(p).read_text().splitlines()]
def thumb(pic,box,ratio,w,h):
    x,y,u,v=box
    width=min(pic.width,round(max(u-x,v-y)*ratio))
    height=min(pic.height,round(width*h/w))
    l=min(pic.width-width,max(0,round((x+u-width)*.5)))
    t=min(pic.height-height,max(0,round((y+v-height)*.5)))
    return pic.crop((l,t,l+width,t+height)).resize((w,h),Image.Resampling.LANCZOS)
def font(px,bold=False):
    return ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-"+("Bold" if bold else "Regular")+".ttc",px,index=2)
def export():
    v2=Path("../tsr-gain-20261230")
    dest=Path("deliver");dest.mkdir(exist_ok=True)
    featured=["B157","B206","B275"]
    labels={"Ban_Overtaking":"禁止超车","Ban_NoEntry":"禁止驶入","Ban_TurnLeft":"禁止左转","Ban_TurnRight":"禁止右转","Ban_Turn":"禁止掉头","max_speed":"限速","Ban_NoPass":"禁止通行"}
    data=[]
    board=Image.new("RGB",(1224,874),"#f1f4f6")
    draw=ImageDraw.Draw(board)
    for j,title in enumerate(["实采原图","V2 替换","V3.1 保留原牌边框"]):
        draw.text((12+404*j,7),title,font=font(23,True),fill="#087565" if j==2 else "#21344d")
    checks=[read(v2/"qc.jsonl")+read(v2/"extra/qc.jsonl"),read("qc.jsonl"),read("rim/qc.jsonl")]
    semantics=[read(p) for p in ("v2sem.jsonl","sem.jsonl","rim/sem.jsonl")]
    with (dest/"qc.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f)
        w.writerow(["编号","版本","国家","目标","独立定位","IoU","像素","独立牌义","原因","共同通过","图像摘要"])
        for i,r in enumerate(read("rim/result.jsonl")):
            for j,name in enumerate(("V2","V3","V3.1")):
                a,b=checks[j][i],semantics[j][i]
                assert a["output_sha"]==b["output_sha"] and a["sha"]==b["sha"]==r["sha"]
                ok=a["accepted"] and b["decision"]=="support"
                w.writerow([r["idx"],name,r["country"],r["code"],a["matched"],a["iou"],a["pixel_ok"],b["decision"],b["reason"],ok,a["output_sha"]])
            if not ok:continue
            idx=r["idx"]
            row=dict(id=idx,cc=r["country"],label=labels[r["code"]]+(" "+str(r["number"]) if r["number"] else ""),img=[],iou=round(a["iou"],3))
            for j,(key,hashkey) in enumerate([("original","sha"),("v2_path","v2_sha"),("path","output_sha")]):
                raw=Path(r[key]).read_bytes()
                assert hashlib.sha256(raw).hexdigest()==r[hashkey]
                pic=Image.open(io.BytesIO(raw)).convert("RGB")
                buf=io.BytesIO()
                thumb(pic,r["box"],2.25,320,320).save(buf,"JPEG",quality=95)
                row["img"].append(base64.b64encode(buf.getvalue()).decode())
                if idx in featured:
                    yy=51+featured.index(idx)*273
                    board.paste(thumb(pic,r["box"],3.45,392,230),(12+404*j,yy))
                    (dest/(idx+"-"+str(j)+".jpg")).write_bytes(raw)
                    draw.text((15,yy+234),idx+"   "+r["country"]+"    "+row["label"],font=font(17),fill="#365065")
            data.append(row)
    assert len(data)==79
    data.sort(key=lambda r: featured.index(r["id"]) if r["id"] in featured else 8)
    board.save(dest/"compare.jpg",quality=96,subsampling=0)
    viewer="""<!DOCTYPE html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TSR · V3.1 实采与仿真</title>
<style>body{background:#f2f5f6;color:#19324a;font:16px system-ui;margin:auto;padding:2.5vw;max-width:1280px}h1{font-size:26px}section{display:grid;grid-template-columns:repeat(3,1fr);gap:1vw}figure{margin:0;background:white;border-radius:9px;padding:1vw}img{width:100%;margin-top:10px}button,select,a{border-radius:6px;padding:8px;background:white;color:inherit;font:inherit;border:1px solid #bccbd7}button{cursor:pointer}button:disabled{opacity:.45}nav{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:18px 0}p{color:#506579}#info{flex:1}figure:last-child{color:#087565}small{line-height:2}figcaption{font-weight:600}</style>
<h1>同一牌位的三种画面</h1>
<p>79 组 V3.1 通过定位、像素和独立牌义复核的局部图。V2 为同一替换目标的对照。箭头键翻页，前 3 组可查看整帧。</p>
<nav><select id="pick" aria-label="样本"></select><button id="full">显示整帧</button><span id="info"></span><button id="prev">上一组</button><button id="next">下一组</button></nav>
<section><figure><figcaption>实采原图</figcaption><img></figure><figure><figcaption>V2</figcaption><img></figure><figure><figcaption>V3.1 场景匹配</figcaption><img></figure></section>
<small>图片只用于离线研究。IoU 指独立定位和替换框重叠度，不是细分类准确率。完整画面请在本机解压后打开。</small>
<script>const rows=JSONDATA,el=id=>document.getElementById(id);let i=0,full=false;
rows.forEach((r,k)=>el("pick").add(new Option((k+1)+" · "+r.id+" "+r.cc+" "+r.label,k)));
function show(k){i=Math.max(0,Math.min(rows.length-1,k));const r=rows[i];el("pick").selectedIndex=i;el("prev").disabled=i===0;el("next").disabled=i===rows.length-1;el("full").hidden=i>=3;if(i>=3)full=false;el("full").textContent=full?"显示局部":"显示整帧";el("info").textContent=(i+1)+" / "+rows.length+"　IoU "+r.iou;document.querySelectorAll("img").forEach((x,j)=>{x.src=full?r.id+"-"+j+".jpg":"data:image/jpeg;base64,"+r.img[j];x.alt=r.id+" "+j})}
el("prev").onclick=()=>show(i-1);el("next").onclick=()=>show(i+1);el("full").onclick=()=>{full=!full;show(i)};el("pick").onchange=e=>show(+e.target.value);document.onkeydown=e=>{if(e.target.tagName!=="SELECT"&&e.key==="ArrowRight")show(i+1);if(e.target.tagName!=="SELECT"&&e.key==="ArrowLeft")show(i-1)};show(0)</script></html>"""
    (dest/"index.html").write_text(viewer.replace('JSONDATA',json.dumps(data,ensure_ascii=False)))
    shutil.copy2("gap.json",dest/"gap.json")
if __name__=="__main__":export()
