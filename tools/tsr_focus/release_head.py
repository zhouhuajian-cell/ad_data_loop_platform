from pathlib import Path
import cv2, json, hashlib, numpy as np
from functools import lru_cache
from classify35 import Head,encode
from ro_predict2 import refine
from focus import norm
from appearance import appearance
ROOT=Path(__file__).resolve().parent
VERSION='semantic35-1.0.0-rc.2'
@lru_cache(maxsize=1)
def weights():
    for f,h in json.loads((ROOT/'manifest.json').read_bytes()).items():
        if hashlib.sha256((ROOT/f).read_bytes()).hexdigest()!=h:
            raise ValueError('bad RC2 release digest: '+f)
    return (Head(ROOT),*[dict(np.load(ROOT/f,allow_pickle=False)) for f in ('review_head.npz','icon.npz','zone.npz')])

def rerank(features,tiles,prior):
    head,m,icon,zone=weights()
    if len(tiles)!=len(prior) or not np.isfinite(features).all():
        raise ValueError('invalid semantic input')
    old=np.array([head.codes.index(p['fine_code']) for p in prior])
    first=head.infer(features,np.array([p['fine_code'] for p in prior]),tiles)
    for n,t in enumerate(tiles):
        if min(t.shape[:2])<11 and first[n]['code']!=prior[n]['fine_code']:
            first[n]['semantic']=prior[n]['fine_code']
    rc1=np.array([head.codes.index(v['semantic']) for v in first])
    return decide(features,tiles,prior,old,rc1)

def decide(features,tiles,prior,old,rc1):
    head,m,icon,zone=weights()
    ims=np.stack([cv2.resize(im,(80,80)) for im in tiles])
    z=norm(features-m['mu'])
    L=z@m['B'][:-1]+m['B'][-1]
    sim=z@m['Z'].T
    N=np.stack([sim[:,m['labels']==c].max(1) for c in m['classes']],axis=1)
    ids=np.where(np.isin(old,[20,21])|np.isin(rc1,[20,21]))[0]
    v=np.zeros((len(z),4))
    if len(ids):
        V=np.stack([appearance(ims[i]) for i in ids])
        v[ids]=np.exp(6*(V@icon['bank'].T-1))@icon['beta']
    Z=np.exp(3*(z@zone['Z'].T-1))@zone['beta']
    final=refine(old,rc1,L,N,v,Z,ims)
    results=[]
    for prev,i in zip(prior,final):
        c=head.codes[i] if i<35 else 'Other'
        item=dict(prev,fine_model=VERSION,semantic_code=head.codes[i])
        if c!=prev['fine_code'] or i>=35:
            item.update(fine_code=c,fine_conf=None,fine_score=None,original_score=prev['fine_conf'],
                        predicted_fine_code=prev['fine_code'],needs_review=True,
                        fine_bucket='Other' if c=='Other' else 'target',
                        fine_decision='open_set' if i>=35 else 'semantic35_rc2',
                        semantic_name=head.names[i],semantic_note='RC2 · '+(head.names[i] if i>=35 else '二次分类，待复核'))
        results.append(item)
    return results

def apply(im,boxes,eng,prior):
    tiles=[]
    for x,y,r,b in boxes:
        dx=.12*(r-x);dy=.12*(b-y)
        tiles.append(im[max(0,int(y-dy)):int(np.ceil(b+dy)),max(0,int(x-dx)):int(np.ceil(r+dx))])
    feats=np.vstack([encode(tiles[j:j+32],eng._dino_s,eng.device) for j in range(0,len(tiles),32)])
    return rerank(feats,tiles,prior)
