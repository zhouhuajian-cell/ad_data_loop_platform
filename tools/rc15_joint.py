"""Create candidate-only local crop indices for aligned detector/semantic comparisons."""
import sys,math,os,io,json
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from rc15_freeze import ROOT,M,SIGN,check,sha,save,read,local
from rc15_detect import setup
from rc13_eval import decide,combine
from rc10_pr_fusion import confidence,Policy
from rc11_metrics import iou,short_side

WEAK=ROOT/'weak'
SIGNS=SIGN/'sign'
TOP=SIGN/'joint14'


def read_hits(split,arm):
    p=ROOT/'pred'/split/arm
    info=read(p/'done.json')
    blob=(p/'hits.json').read_bytes()
    check(sha(blob)==info['digest'],'feature drift')
    a=json.loads(blob)
    check(len(a)==info['n'],'incomplete')
    return a


def detect(t0,m,l,f,cfg):
    cc=t0['country']; cut={'AT':.92,'CZ':.90,'DE':.85,'RO':.89}.get(cc,.89)
    ds=[dict(box=h['box'],source=h,score=confidence(h,Policy()))for h in m]
    route='ML' if cc=='CZ' else 'MLF'
    row=t0,cut,ds,l,f
    base=decide(row,'M',None)
    joint=decide((dict(country='AT'),cut,ds,l,f),route,cfg[route])
    def field(d):return [d['box'],d['score']]
    # Extra candidate evidence used only in independent alternatives.
    allhits=[]
    for d in combine(ds,l,f,'MLF'):
        b=d['box'];features=d['features']
        if short_side(b)<20:continue
        z=cfg['MLF']['bias']+sum(x*y for x,y in zip(features,cfg['MLF']['weights']))
        allhits.append([b,1/(1+math.exp(-z)),features])
    return list(map(field,base)),list(map(field,joint)),allhits


def image(t):
    import cv2,numpy as np
    p=Path(t['path']);check(p.resolve()==p and M in p.parents,'path')
    raw=p.read_bytes();check(sha(raw)==t['sha'],'frame')
    return cv2.imdecode(np.frombuffer(raw,np.uint8),1)


def main(split):
    sys.path.insert(0,str(WEAK))
    from rc12_signnet import crop
    from rc13_outer import outer
    from rc15_weak_data import context
    import cv2,numpy as np
    cv2.setNumThreads(1)
    cfg=read(ROOT/'code/routes.json')
    d=ROOT/'cache'/split
    check(d.resolve()==d,'dest')
    d.mkdir(parents=True,exist_ok=True)
    images=read(ROOT/'locked'/(split+'.inputs'))
    arms=[read_hits(split,a) for a in 'mlf']
    check(all([r['sha']for r in a]==[t['sha']for t in images] for a in arms),'order')
    def prepare(args):
        t,m,l,f=args
        a,b,c=detect(t,m['hits'],l['hits'],f['hits'],cfg)
        im=image(t)
        if t['country']=='AT':
            for v in b:
                if short_side(v[0])>=24:v[0]=outer(im,v[0])
        boxes=list(dict.fromkeys(tuple(r[0]) for r in a+b+c))
        return dict(sha=t['sha'],country=t['country'],M=a,J=b,pool=c,boxes=boxes),[(crop(im,x),context(im,x)) for x in boxes]
    patches=[];index=[]
    with ThreadPoolExecutor(4) as workers:
        for i,(info,pairs) in enumerate(workers.map(prepare,zip(images,*arms))):
            index.append(info);patches.extend(pairs)
            if i%200==0:print(split,i,len(patches))
    for k,name in enumerate(['crop','wide']):
        with (d/(name+'.npy')).open('xb')as f:np.save(f,np.stack([x[k]for x in patches]))
    save(d/'index.json',index)
    print('complete',split,len(index),len(patches),sha((d/'index.json').read_bytes()))


if __name__=='__main__':
    setup()
    for arg in sys.argv[1:]:main(arg)
