"""Transfer training anchors to adjacent 2M frames, retaining an auditable track before review."""
from rc15_freeze import *
from rc15_real import DEST
import numpy as np, cv2
from PIL import ImageDraw


def imread(path,sid):
    raw=path.read_bytes()
    check(sha(raw)==sid,'frame')
    return cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)


def score_patch(img,b):
    l,t,r,v=map(int,b)
    return img[t:v,l:r]


def project(src,b,ref):
    def feat(im):
        obj=cv2.SIFT_create(nfeatures=2000,contrastThreshold=.018)
        pts,desc=obj.detectAndCompute(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),None)
        return np.array([p.pt for p in pts]),desc
    A,u=feat(src);B,v=feat(ref)
    if u is None or v is None:return None
    a=cv2.BFMatcher().knnMatch(u,v,k=2)
    ids=[(m.queryIdx,m.trainIdx) for m,q in a if m.distance<q.distance*.75]
    if len(ids)<9:return None
    x,y,r,d=b
    pairs=sorted(ids,key=lambda p:np.linalg.norm(A[p[0]]-[(x+r)/2,(y+d)/2]))[:50]
    ip,jp=np.array(pairs).T
    h,mask=cv2.estimateAffinePartial2D(A[ip],B[jp],ransacReprojThreshold=8.)
    if h is None or mask.sum()<6:return None
    return [*list(h@np.array([x,y,1])),*list(h@np.array([r,d,1]))]


def search(im,b,tpl,scale,diff):
    x,y,r,v=b;w=r-x;h=v-y
    cx,cy=(r+x)/2,(v+y)/2
    if w<=0 or h<=0:return None
    win=min(240,max(35,round(abs(cx-960)*.10),int(max(w,h)*.85))) if diff else max(40,round(max(w,h)*.5))
    l=max(0,int(x-win));t=max(0,int(y-win))
    part=im[t:min(1080,int(v+win)),l:min(1920,int(r+win))]
    best=None
    for a in scale:
        pw,ph=round(a*w),round(a*h)
        if min(pw,ph)<11 or pw>part.shape[1] or ph>part.shape[0] or max(pw,ph)>480:continue
        target=cv2.resize(tpl,(pw,ph))
        z=cv2.matchTemplate(part,target,cv2.TM_CCOEFF_NORMED)
        _,s,_,(u,q)=cv2.minMaxLoc(z)
        if best is None or best[0]<s:best=s,[l+u,t+q,l+u+pw,t+q+ph]
    return best


def track(event):
    frames=event['frames'];i0=min(range(len(frames)),key=lambda i:abs(frames[i]['time']-event['center']))
    row=event['anchor'];a=row['box']
    src=imread(Path(row['path']),row['sha'])
    tpl=score_patch(src,a)
    def img(i):
        sid=frames[i]['sha']
        return imread(DEST/'frames'/(sid+'.jpg'),sid)
    ref=img(i0)
    b=project(src,a,ref)
    picked={}
    if b is None:return picked
    b0=search(ref,b,tpl,[.74,.84,.92,1.,1.08,1.17,1.27],False)
    if not b0 or b0[0]<.43:return picked
    picked[i0]=b0
    seed=score_patch(ref,b0[1])
    for direction in (-1,1):
        b=b0[1]
        for i in range(i0+direction,len(frames) if direction==1 else -1,direction):
            frame=img(i)
            best=search(frame,b,seed,[.69,.76,.84,.92,1.,1.09,1.18,1.28,1.44],True)
            if not best or best[0]<.53:break
            picked[i]=best
            b=best[1]
    return picked


def main():
    local()
    cv2.setNumThreads(1)
    events=read(DEST/'events.json')
    pack=[]
    for k,e in enumerate(events):
        picked=track(e)
        print(e['id'],e['code'][7:10],len(picked))
        a=e['anchor']
        for i,(v,b) in sorted(picked.items()):
            record=dict(e['frames'][i],event=e['id'],index=i,anchor=a['sha'],code=e['code'],country=e['country'],box=b,score=v)
            pack.append(record)
    save(DEST/'tracks.json',pack)
    for batch in range(0,len(events),12):
        jobs=events[batch:batch+12]
        page=Image.new('RGB',(18*92,len(jobs)*96),'#1a2636');draw=ImageDraw.Draw(page)
        for j,e in enumerate(jobs):
            y=j*96;a=e['anchor']
            draw.text((0,y),'%02d %s %s'%(e['id'],a['country'],a['code'][7:10]),fill='white')
            patch=Image.open(a['path']).crop(a['box'])
            page.paste(patch.resize((76,76)),(5,y+16))
            for t in pack:
                if t['event']!=e['id']:continue
                left,top,r,b=t['box'];x=(t['index']+1)*92
                w=r-left;h=b-top
                patch=Image.open(DEST/'frames'/(t['sha']+'.jpg')).crop((left-w*.1,top-h*.1,r+w*.1,b+h*.1))
                page.paste(patch.resize((86,76)),(x,y+16))
                draw.text((x,y),'%d %d %d'%(t['index'],min(w,h),round(t['score']*100)),fill='#9adcf3')
        with (DEST/('review-%02d.jpg'%batch)).open('xb')as f:page.save(f,'JPEG',quality=90)
    print('done',len(pack))


if __name__=='__main__':main()
