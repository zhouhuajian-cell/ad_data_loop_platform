import re,hashlib,json,sys,cv2
from pathlib import Path
import numpy as np
import release_head as rc2
import rc3_infer as rc3
ROOT=Path(__file__).resolve().parent
VERSION='semantic35-1.0.0-rc.3'
def version(mode):return VERSION if mode=='lite' else VERSION+'-full'
def validate():
    for name,sha in json.loads((ROOT/'manifest.json').read_bytes()).items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=sha:raise ValueError('invalid RC3 artifact '+name)
    rc2.weights();rc3.weights()
def apply(image,boxes,eng,prior):
    tiles=[]
    for x,y,r,b in boxes:
        dx=.12*(r-x);dy=.12*(b-y)
        tiles.append(image[max(0,int(y-dy)):int(np.ceil(b+dy)),max(0,int(x-dx)):int(np.ceil(r+dx))])
    X=np.vstack([rc2.encode(tiles[j:j+32],eng._dino_s,eng.device) for j in range(0,len(tiles),32)])
    base=rc2.rerank(X,tiles,prior)
    for result,seed in zip(base,prior):
        result['fine_model']=seed['fine_model']
    return base,X,tiles
def store(db,token,result,X,tiles):
    # Temporary per-box vectors and scores are only kept in the partial database.
    m=rc3.weights()
    z=(X-m['mu']);z/=np.linalg.norm(z,axis=1,keepdims=True).clip(1e-6)
    votes=np.zeros((len(z),5),dtype='f')
    if all(h['fine_code']=='Other' for h in result):
        views=[cv2.resize(t,(80,80)) for t in tiles]
        votes=rc3.score(z,rc3.shape(views).reshape(len(z),-1),m)
    if not np.isfinite(votes).all() or not np.isfinite(z).all():raise ValueError('invalid embedding')
    db.execute('insert or replace into aux values(?,?,?)',(token,z.astype('f').tobytes(),votes.astype('f').tobytes()))
def token(row):
    return row['sha256']+':'+hashlib.sha256(json.dumps([h['box'] for h in row['hits']],separators=(',',':')).encode()).hexdigest()
def stamp(row):
    a=Path(row['path']).stem.split('_')
    if len(a)>1 and re.fullmatch('[0-9]{13}',a[1]):return int(a[1])
    return -1
def finish(db,rows):
    codes=rc2.weights()[0].codes
    records=[];clock=[];labels=[];features=[]
    for row in rows:
        k=token(row)
        text,x,v=db.execute('select result,x,v from predictions join aux using(id) where id=?',(k,)).fetchone()
        preds=json.loads(text)
        X=np.frombuffer(x,'f').reshape(len(preds),-1)
        if X.shape[1]!=768:raise ValueError('feature dimensions')
        inds=[codes.index(a['fine_code']) for a in preds]
        if not any(inds):records.append((k,stamp(row)))
        else:
            for i,c in enumerate(inds):
                if c and stamp(row)>=0:
                    clock.append(stamp(row));labels.append(c);features.append(X[i])
    idx=np.argsort(clock,kind='stable');times=np.array(clock)[idx]
    feats=np.array(features,dtype='f')[idx];refs=np.array(labels)[idx]
    changed=0
    for k,t in records:
        text,x,v=db.execute('select result,x,v from predictions join aux using(id) where id=?',(k,)).fetchone()
        preds=json.loads(text);X=np.frombuffer(x,'f').reshape(len(preds),-1)
        S=np.frombuffer(v,'f').reshape(len(preds),5)
        hints=np.zeros((len(preds),2))
        if t>=0:
            left,right=np.searchsorted(times,[t-5499,t+5500])
            if right>left:
                sims=X@feats[left:right].T
                best=np.argmax(sims,axis=1)
                hints[:,0]=refs[left+best];hints[:,1]=sims.max(1).round(3)
        sizes=np.array([min(r-l,b-y) for l,y,r,b in [p['review_box'] for p in preds]])
        choices=rc3.gate(S,hints,sizes)
        for pred,j in zip(preds,choices):
            if not j or pred.get('semantic_code') in ('NonSign','Warning_FallingRocks'):continue
            pred.update(fine_code=codes[j],semantic_code=codes[j],fine_conf=None,fine_score=None,
                        original_score=pred['fine_conf'],predicted_fine_code='Other',needs_review=True,
                        fine_bucket='target',fine_decision='semantic35_rc3_recovery',semantic_note='RC3 · 补分类，待复核')
            pred.pop('semantic_name',None)
            changed+=1
        if choices.any():db.execute('update predictions set result=? where id=?',(json.dumps(preds,ensure_ascii=False),k))
    db.execute('drop table aux')
    return changed
