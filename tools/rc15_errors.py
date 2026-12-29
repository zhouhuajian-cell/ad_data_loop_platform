"""Inspect missed proposals and apparent false positives on adaptation cohorts only."""
from rc15_freeze import *
from rc11_metrics import iou,rank,match,short_side
from rc10_pr_fusion import confidence,Policy
from PIL import ImageDraw


def errors(panel):
    check(panel in ('cal','transfer'),'no peeking')
    rows=read(ROOT/'locked'/(panel+'.json'))
    detections=read(ROOT/'pred'/panel/'m/hits.json')
    misses=[];fps=[]
    for t,r in zip(rows,detections):
        check(t['sha']==r['sha'],'mismatch')
        gt=[x[0] for x in t['gt']]
        proposals=[dict(score=confidence(h,Policy()),box=h['box'])for h in r['hits']]
        hits,_=rank(dict(front=gt,ignore=t['ignore']),[x for x in proposals if x['score']>=.55])
        ids=match(hits,.5)
        for i,b in enumerate(gt):
            if short_side(b)<24 or i in ids:continue
            ov,score=max([(iou(b,p['box']),p['score'])for p in proposals]+[(0.,0.)])
            misses.append((t,b,'%.2f/%.2f'%(ov,score),ov))
        for (_,b,_),i in zip(hits,ids):
            if short_side(b)>=24 and i is None:
                ov=max([iou(b,g)for g in gt]+[0.])
                fps.append((t,b,'%.2f'%ov,ov))
    for name,lst in [('fp',fps),('fn',misses)]:
        print(name,len(lst),Counter('absent' if v<.1 else 'offset' if v<.5 else 'low' for t,b,q,v in lst))
        chosen=sorted(lst,key=lambda v:sha((v[0]['sha']+str(v[1])).encode()))[:80]
        page=Image.new('RGB',(8*174,10*136),'#142638')
        draw=ImageDraw.Draw(page)
        for j,(t,b,q,_) in enumerate(chosen):
            x,y,u,v=b
            p=max(14,.35*max(u-x,v-y))
            a,c=max(0,int(x-p)),max(0,int(y-p))
            im=Image.open(t['path']).convert('RGB')
            part=im.crop((a,c,min(im.width,int(u+p)),min(im.height,int(v+p))))
            s=min(166/part.width,113/part.height)
            pic=part.resize((round(s*part.width),round(s*part.height)))
            m,n=174*(j%8),136*(j//8)+17
            page.paste(pic,(m,n))
            draw.rectangle((m+(x-a)*s,n+(y-c)*s,m+(u-a)*s,n+(v-c)*s),outline='cyan')
            draw.text((m,n-16),'%d %s %s'%(j,t['country'],q),fill='white')
        with (ROOT/(panel+'-'+name+'.jpg')).open('xb') as f:page.save(f,'JPEG',quality=90)


if __name__=='__main__':
    local();errors(sys.argv[1])
