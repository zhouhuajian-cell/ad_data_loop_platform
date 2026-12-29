"""Blind diagnostic: randomly mix all proposal crops, never sort by confidence or read GT."""
from rc16_policy import *
from rc15_freeze import sha
from PIL import Image,ImageDraw
import random,zipfile,io


def render():
    local()
    crops=[];meta=[]
    for name in ('hold','site'):
        base=ROOT/'cache'/name
        im=np.load(base/'wide.npy',mmap_mode='r')
        ix=read(base/'index.json');pos=0
        for t in ix:
            rows=t['pool'] if name=='hold' else t['J']
            for b,*_ in rows:
                if short_side(b)<20:continue
                j=t['boxes'].index(b)
                if name=='site':
                    # Uniform decoys from historical images; no references or outputs consulted.
                    if int(t['sha'][:8],16)%85:continue
                crops.append(im[pos+j])
                meta.append(dict(sha=t['sha'],box=b,source=name))
            pos+=len(t['boxes'])
        check(pos==len(im),'count')
    order=list(range(len(meta)))
    random.Random(1602).shuffle(order)
    save(D/'blind-key.json',[meta[i]for i in order])
    with zipfile.ZipFile(D/'blind.zip','x')as archive:
        for i in range(0,len(order),100):
            panel=Image.new('RGB',(1360,1480),'#111e2c')
            draw=ImageDraw.Draw(panel)
            for j,k in enumerate(order[i:i+100]):
                l,y=136*(j%10),148*(j//10)
                face=Image.fromarray(crops[k][:,:,::-1]).resize((132,130),Image.Resampling.BICUBIC if hasattr(Image,'Resampling') else Image.BICUBIC)
                panel.paste(face,(l,y+16))
                draw.text((l+2,y+1),'%04d'%(i+j),fill='#99f6de')
                for a,x in [(l+33,1),(l+99,-1)]:
                    for b,z in [(y+52,1),(y+110,-1)]:
                        draw.line([(a,b+4*z),(a,b),(a+4*x,b)],fill='#54e4dc')
            buf=io.BytesIO();panel.save(buf,format='JPEG',quality=95)
            archive.writestr('batch-%02d.jpg'%(i//100),buf.getvalue())
    print(len(order),sha((D/'blind.zip').read_bytes()))


if __name__=='__main__':render()
