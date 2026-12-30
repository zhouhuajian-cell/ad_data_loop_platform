"""Pure one-to-one scoring for exhaustively reviewed scopes, independent of detector."""
from collections import Counter,defaultdict
import math,hashlib,json
def key(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def area(b):
    x,y,u,v=b
    return max(0,u-x)*max(0,v-y)
def overlap(a,b):
    return area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
def iou(a,b):
    n=overlap(a,b)
    return n/max(1e-9,area(a)+area(b)-n)
def valid(b):
    return len(b)==4 and all(math.isfinite(v) for v in b) and 0<=b[0]<b[2]<=640 and 0<=b[1]<b[3]<=360
def score_frame(classes,gt,ignore,pred,threshold=.5):
    if not (0<threshold<=1) or len(set(classes))!=len(classes):raise ValueError('taxonomy or IoU')
    if not all(k in classes and valid(b) for k,b in gt) or not all(valid(b) for b in ignore):raise ValueError('reference')
    if not all(k in classes and 0<=s<=1 and valid(b) for k,s,b in pred):raise ValueError('prediction')
    stats={c:Counter(frames=1) for c in classes}
    used=set();events=[];matrix=Counter();miss=[]
    for c,b in gt:stats[c]['gt']+=1
    for c,q,b in sorted(pred,key=lambda r:-r[1]):
        best,j=max([(iou(b,g),i) for i,(k,g) in enumerate(gt) if i not in used and k==c]+[(0,-1)])
        if best>=threshold:
            used.add(j);stats[c]['tp']+=1;matrix[c,c]+=1
        elif (not any(iou(b,g)>=threshold for k,g in gt) and
              any(overlap(b,a)/area(b)>=.5 for a in ignore)):
            stats[c]['ignored']+=1;continue
        else:
            stats[c]['fp']+=1;miss.append((c,q,b))
            events.append(dict(kind='FP',category=c,box=b,score=q))
        stats[c]['pred']+=1
    # Only off-diagonal matches left after correct detections are paired as confusion.
    wrong=set()
    for c,q,b in miss:
        o,j=max([(iou(b,g),i) for i,(k,g) in enumerate(gt) if i not in used|wrong and k!=c]+[(0,-1)])
        if o>=threshold:wrong.add(j);matrix[gt[j][0],c]+=1
        else:matrix['background',c]+=1
    for j,(c,b) in enumerate(gt):
        if j in used:continue
        if j not in wrong:matrix[c,'miss']+=1
        stats[c]['fn']+=1;events.append(dict(kind='FN',category=c,box=b))
    for v in stats.values():
        v.update(img_gt=int(v['gt']>0),img_pred=int(v['pred']>0),img_tp=int(v['pred']>0 and v['gt']>0),
                 empty_fp=int(not v['gt'] and v['pred']>0))
    return stats,matrix,events
def pr(v,prefix=''):
    t,p,g=[v[prefix+x] for x in ('tp','pred','gt')]
    return (t/p if p else None,t/g if g else None,2*t/(p+g) if p+g else None)
def scope(box,label):
    w,h=box[2]-box[0],box[3]-box[1]
    if label in ('car','truck'):return max(w,h)>=40 and min(w,h)>=15
    return max(w,h)>=15 and min(w,h)>=5
def passes(arm,base,high):
    if arm not in ('base','multi','strict'):raise ValueError('arm')
    rows=[]
    for name,q,b in base:
        support=max((s for n,s,z in high if n==name and iou(b,z)>=.5),default=0)
        score=q if arm=='base' else max(q,.5*(q+support))
        if score>=.45 or (arm!='base' and score>=.30 and support>=.35):
            rows.append([name,score,b])
    if arm!='base':
        for name,q,b in high:
            if q<(.45 if arm=='multi' else .60):continue
            if any((k==name or {name,k}<={'car','truck','bus'} or {name,k}<={'bicycle','motorcycle'}) and iou(z,b)>.45 for k,_,z in rows):continue
            rows.append([name,q,b])
    return sorted(rows,key=lambda x:-x[1])
def predict(arm,base,high):
    rows=passes(arm,base,high)
    wheels=[b for c,s,b in rows if c in ('bicycle','motorcycle')]
    out=[]
    for c,q,b in rows:
        if c in ('bus','bicycle'):continue
        if c=='person':
            x=(b[0]+b[2])/2
            def riding(w):
                margin=0 if arm=='base' else .08*(w[2]-w[0])
                return w[0]-margin<=x<=w[2]+margin and b[1]<w[1] and w[1]<=b[3]<=w[3]+.25*(w[3]-w[1])
            c='rider' if any(riding(w) for w in wheels) else 'pedestrian'
        if not scope(b,c):continue
        if any(c==k and iou(b,z)>.65 for k,_,z in out):continue
        out.append([c,q,b])
    return out
