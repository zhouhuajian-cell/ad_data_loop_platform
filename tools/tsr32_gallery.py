"""Evidence sheet for the offline pipeline. All panels share the same source viewport."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def rows(p):
    return list(map(json.loads,Path(p).read_text().splitlines()))

def accepted(d):
    rs,qs,ss=[rows(d+'/'+n+'.jsonl') for n in ('result','qc','semantic')]
    assert len(rs)==len(qs)==len(ss)
    for r,q,s in zip(rs,qs,ss):
        assert r['output_sha']==q['output_sha']==s['output_sha']
        if q['accepted'] and s['decision']=='support':
            yield r

def panel(r):
    a,b,c,d=r["src_box"]
    radius=round(1.18*max(c-a,d-b))
    x,y=round((a+c)/2)-radius,round((b+d)/2)-radius
    tri="old_box" in r
    orig=Image.open(r["original"]).convert("RGB")
    sheet=Image.new("RGB",(930,362),"#f5f8fa")
    font=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',17)
    draw=ImageDraw.Draw(sheet)
    for i,(im,title) in enumerate([(orig,"实采原图"),(orig if tri else Image.open(r["v31_path"]),"旧框与修正框" if tri else "V3.1"),(Image.open(r["path"]),"V3.2")]):
        crop=im.crop((x,y,x+radius*2,y+radius*2)).resize((300,300),Image.Resampling.BICUBIC)
        if tri and i==1:
            for key,col in [("src_box","#13efbb"),("old_box","#ff7540")]:
                rect=[(v-[x,y][j%2])*150/radius for j,v in enumerate(r[key])]
                ImageDraw.Draw(crop).rectangle(rect,outline=col,width=2)
        left=9+i*306
        sheet.paste(crop,(left,52))
        draw.text((left+3,13),title,fill="#007662" if i==2 else "#132e48",font=font)
    draw.text((290,13),r['idx'],anchor='ra',fill='#486079',font=font)
    return sheet

def main():
    dest=Path('gallery')
    dest.mkdir()
    src=list(accepted('circle'))+list(accepted('triangle'))
    def order(r):
        x,y,u,v=r['src_box']
        return (r['idx']!='A50','old_box' not in r,-min(u-x,v-y))
    src.sort(key=order)
    assert src[0]['idx']=='A50'
    cards=[]
    preview=Image.new('RGB',(930,724))
    for i,r in enumerate(src):
        sheet=panel(r)
        if i<2:preview.paste(sheet,(0,362*i))
        sheet.save(dest/(r['idx']+'.png'))
        cards.append(f'<option value="{r["idx"]}">{i+1} · {r["country"]} · {r["idx"]} · {r["code"]}</option>')
    preview.save(dest/'compare.png')
    (dest/'index.html').write_text("""<!doctype html><meta charset="utf-8"><title>TSR V3.2 · 实采对照</title>
<style>body{max-width:1050px;margin:5vh auto;padding:0 16px;color:#142d43;font:16px system-ui}button,select{font:inherit;padding:8px;border:1px solid #bdcfdb;border-radius:6px;background:white;color:inherit}img{width:100%;margin:20px 0}p{color:#536c80}</style>
<h2>TSR V3.2 · 实采对照</h2><p>定位、像素与独立牌义检查均通过的离线样本。圆牌对比两个版本，三角牌中列橙色为旧框，绿色为三点修正框。</p>
<select id="pick">"""+"".join(cards)+"""</select> <button onclick="step(-1)">上一组</button> <button onclick="step(1)">下一组</button>
<img id="view" alt="实采与仿真对照"><script>
const p=document.querySelector('select')
function step(n){p.selectedIndex=(p.selectedIndex+n+p.length)%p.length;document.querySelector('img').src=p.value+'.png'}
p.onchange=()=>step(0);document.onkeydown=e=>{if(e.target===p)return;if(e.key==='ArrowLeft')step(-1);if(e.key==='ArrowRight')step(1)};step(0)
</script>""",encoding="utf8")

if __name__=='__main__':main()
