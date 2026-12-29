"""Review contact sheet. No metric changes or relabeling."""
from rc11_common import read_panel,check,verified,R,isolate
import json
import io


def main():
    isolate()
    from PIL import Image,ImageDraw
    out=R/'atcz'
    todo=json.loads((out/'uncovered.json').read_bytes())
    frames={(p,t['sha']):t for p in ['native','external'] for t in read_panel(p)}
    page=Image.new('RGB',(1100,200*((len(todo)+4)//5)),'#111827')
    draw=ImageDraw.Draw(page)
    for k,(p,cc,sid,b,overlap) in enumerate(todo):
        t=frames[p,sid]
        check(b in t['labels']['front'] and cc==t['country'],'review mismatch')
        from pathlib import Path
        im=Image.open(io.BytesIO(verified(Path(t['path']),sid))).convert('RGB')
        x,y,r,d=b
        a=max(16,(r-x)*.30)
        z=max(16,(d-y)*.30)
        l,u=max(0,int(x-a)),max(0,int(y-z))
        patch=im.crop((l,u,min(im.width,int(r+a)),min(im.height,int(d+z))))
        scale=min(212/patch.width,166/patch.height)
        i=k%5*220+4
        j=k//5*200+22
        page.paste(patch.resize((round(scale*patch.width),round(scale*patch.height))),(i,j))
        draw.rectangle([i+(x-l)*scale,j+(y-u)*scale,i+(r-l)*scale,j+(d-u)*scale],outline='#00fcb8',width=1)
        draw.text((i,j-18),'%02d %s %s IoU %.3f'%(k+1,cc,p,overlap),fill='white')
    with (out/'uncovered.jpg').open('xb') as f:page.save(f,format='JPEG',quality=94)


if __name__=='__main__':main()
