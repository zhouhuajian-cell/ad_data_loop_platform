"""Proposal-assisted recovery around training events. Candidate tracks require visual review."""
from rc15_freeze import *
from rc15_real import DEST
import collections
import numpy as np
from PIL import ImageDraw


def cost(ref,b):
    l,t,r,v=ref
    a,c,x,y=b
    diff=math.hypot((x+a-l-r)/2,(y+c-v-t)/2)
    return diff/max(38,.65*max(r-l,v-t))+abs(math.log((x-a)/(r-l)))+abs(math.log((y-c)/(v-t)))


def solve(e,idx):
    k=e['id']; anchor=e['anchor']
    x,y,u,v=anchor['box']
    # Center-to-center projection is used for candidate ranking only.
    def proj(x,y):
        dx,dy=x-1456,y-592
        z=.92-.000000115*(dx**2+dy**2)
        return [959+dx*z,529+dy*z]
    init=proj(x,y)+proj(u,v)
    frames=e['frames'];center=min(range(len(frames)),key=lambda j:abs(frames[j]['time']-e['center']))
    points={}
    for direction in (-1,1):
        z=init
        last=None
        for i in range(center,len(frames) if direction==1 else -1,direction):
            item=frames[i]
            hits=idx[item['sha']]
            if not hits:continue
            choices=[(cost(z,r['box'])-.2*r['detection'],r['box'],r['detection']) for r in hits]
            d,b,sc=min(choices)
            if d>2.35:continue
            points[i]=dict(item,box=b,score=sc,index=i,country=e['country'],event=k,code=e['code'],anchor=anchor['sha'])
            z=b if last is None else [a+.7*(a-g) for a,g in zip(b,last)]
            last=b
    return points


def main():
    local()
    pred=ROOT/'pred/mine/m'
    check((pred/'done.json').exists(),'unfinished')
    idx={r['sha']:r['hits']for r in read(pred/'hits.json')}
    rows=read(DEST/'events.json')
    template={(t['event'],t['index']):t for t in read(DEST/'tracks.json')}
    records=[]
    for batch in range(0,len(rows),10):
        pack=rows[batch:batch+10]
        page=Image.new('RGB',(18*96,len(pack)*104),'#142436')
        draw=ImageDraw.Draw(page)
        for j,e in enumerate(pack):
            key=e['id'];a=e['anchor']
            hits=solve(e,idx)
            y=j*104
            draw.text((0,y),'%02d %s %s'%(key,e['country'],a['code'][7:10]),fill='white')
            source=Image.open(a['path']).crop(a['box'])
            page.paste(source.resize((84,80)),(3,y+19))
            for i in range(len(e['frames'])):
                t=hits.get(i,template.get((key,i)))
                if not t:continue
                t['origin']='detector' if i in hits else 'template'
                records.append(t)
                left,top,r,b=t['box'];x=(i+1)*96;w=r-left;h=b-top
                patch=Image.open(DEST/'frames'/(t['sha']+'.jpg')).crop((left-w*.12,top-h*.12,r+w*.12,b+h*.12))
                page.paste(patch.resize((90,80)),(x,y+18))
                draw.text((x,y),'%d %d %d'%(i,min(w,h),round(t['score']*100)),fill='#ccedff' if i in hits else '#ffdc90')
        with (DEST/('recover-%02d.jpg'%batch)).open('xb') as f:page.save(f,'JPEG',quality=90)
    save(DEST/'recovered.json',records)
    print('proposed',len(records),Counter(r['code'] for r in records))


if __name__=='__main__':main()
