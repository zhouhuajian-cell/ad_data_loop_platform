"""Post-lock error audit. No new operating point or label edits."""
from rc15_accept import *
from PIL import Image,ImageDraw
from rc15_measure import Counter
from rc15_freeze import write
import io


def main():
    local()
    result=read(ROOT/'result.json')
    p=read(ROOT/'candidate-lock.json')
    group=defaultdict(list);samples=[]
    stats=defaultdict(Counter)
    for row,t,s in scored('hold'):
        cc=row['country']
        dets=take(row,p['method'],p['cut'])
        samples.append((row,t,s,dets))
    styles=np.load(G/'hold-style.npy')
    at=0
    for row,t,s,dets in samples:
        cc=row['country'];st=stats[cc]
        boxes=row['boxes']
        code=dict(zip(map(tuple,boxes),styled(s,boxes,styles[at:at+len(boxes)],p['approach'])))
        at+=len(boxes)
        for b,q in row['J']:
            if code[tuple(b)] not in WEAK or short_side(b)<24 or q<.55:continue
            ov,j=max(((iou(b,r),i)for i,(r,_) in enumerate(dets)),default=(0.,-1))
            if ov<.40:dets.append([b,.01*q])
            elif ov>=.60 and code[tuple(dets[j][0])]=='Other':dets[j]=[b,dets[j][1]]
        ref=t['gt']
        a,_=rank(dict(front=[v[0]for v in ref],ignore=t['ignore']),[dict(box=b,score=q)for b,q in dets])
        ids=match(a,.5)
        assigned={i:b for z,(_,b,_)in enumerate(a) if (i:=ids[z]) is not None}
        for (_,b,_),idx in zip(a,ids):
            if short_side(b)>=24 and idx is None:
                ov=max([iou(b,v[0])for v in ref]+[0])
                st['fp']+=1
                group['fp'].append((cc,t['path'],b,code[tuple(b)],'FP %.2f'%ov))
        for j,(b,c,n,q,occ,*_) in enumerate(ref):
            if short_side(b)<24:continue
            if j not in assigned:
                m=max([iou(b,v)for v in boxes]+[0])
                st['fn']+=1;st['candidate' if m>=.5 else 'geometry' if m>=.1 else 'no_box']+=1
                if q=='fuzzy':st['fuzzy']+=1
                if occ!='Level0':st['occlusion']+=1
                group['fn'].append((cc,t['path'],b,c,'FN %.2f'%m))
            elif c in BIZ and c!=code[tuple(assigned[j])]:
                st['semantic']+=1
                group['semantic'].append((cc,t['path'],b,c,code[tuple(assigned[j])]))
    for cc,st in stats.items():
        v=result['panels']['hold']['data']['candidate'][cc]['combined']
        check(st['fp']==v['DETECT']['pred']-v['DETECT']['tp_pred'] and
              st['fn']==v['DETECT']['gt']-v['DETECT']['tp_gt'] and
              st['semantic']==v['BUSINESS']['located']-v['BUSINESS']['tp_gt'],'counter mismatch')
    print(dict(stats))
    save(ROOT/'residuals.json',dict(counts=stats,groups=group))
    for name,errors in group.items():
        for i in range(0,len(errors),60):
            batch=errors[i:i+60]
            page=Image.new('RGB',(1296,150*math.ceil(len(batch)/8)),'#132135')
            dr=ImageDraw.Draw(page)
            for k,(cc,path,b,actual,reason) in enumerate(batch):
                x=162*(k%8);y=150*(k//8)
                l,t,r,v=b;w=r-l;h=v-t
                left,top=max(0,round(l-w*.35)),max(0,round(t-h*.35))
                crop=Image.open(path).crop((left,top,round(r+w*.35),round(v+h*.35)))
                scale=min(154/crop.width,109/crop.height)
                page.paste(crop.resize((round(scale*crop.width),round(scale*crop.height))),(x,y+36))
                dr.rectangle([x+(l-left)*scale,y+36+(t-top)*scale,x+(r-left)*scale,y+36+(v-top)*scale],outline='#78f6e5')
                dr.text((x,y),'%s %03d %s'%(cc,i+k,reason.replace('E_SIGN_','')[:15]),fill='white')
                dr.text((x,y+16),actual.replace('E_SIGN_','')[:24],fill='#94dfec')
            buf=io.BytesIO();page.save(buf,format='JPEG',quality=93)
            write(ROOT/('%s-%03d.jpg'%(name,i)),buf.getvalue())


if __name__=='__main__':main()
