"""Score the single fresh negative sequence separately from human-labeled datasets."""
from rc16_policy import *
from rc15_fused import matrix,expit,apply_rank,revise,PATH,CAB
from rc15_freeze import sha
import json


def inputs():
    sources=read(ROOT/'locked/fresh.inputs')
    cache=ROOT/'cache/fresh'
    ix=read(cache/'index.json')
    check([r['sha'] for r in sources]==[r['sha']for r in ix],'image index')
    sc=dict(np.load(cache/'eval.npz'))
    sc.update(dict(np.load(cache/'extended.npz')))
    for k in ('real','control','extended'):sc[k]=np.mean([sc[k+str(i)]for i in (1501,1502,1503)],axis=0)
    sc.update(crop=np.load(PATH/'fresh-crop.npy'),wide=np.load(PATH/'fresh-wide.npy'),
              embedding=np.load(ROOT/'visual/fresh.npy'),giant=np.load(G/'fresh.npy').astype('f'))
    import torch
    probe=torch.load(ROOT/'visual/probe-real.pt',map_location='cpu',weights_only=True)
    feat=torch.nn.functional.normalize(torch.from_numpy(sc['embedding'])-probe['mean'])*16
    sc['probe']=torch.nn.functional.linear(feat,probe['state']['weight'],probe['state']['bias']).softmax(1).numpy()
    ptr=0
    for row in ix:
        n=len(row['boxes'])
        yield row,{}, {k:v[ptr:ptr+n]for k,v in sc.items()}
        ptr+=n
    check(all(len(v)==ptr for v in sc.values()),'scope')


def main():
    local()
    a=dict(np.load(PATH/'detectors.npz'));b=dict(np.load(G/'params.npz'))
    euro=read(CAB/'fresh.json')
    style=np.load(G/'fresh-style.npy')
    scores=np.load(D/'fresh-scores.npy')
    off=ptr=0;results=[]
    for row,_,sc in apply_rank(inputs(),a):
        revise(row,euro[row['sha']])
        row['scores']=[]
        if row['pool']:
            X=(matrix(row,sc)-b['mean'])/b['scale'];W=b['weights']
            probs=expit(X@W[:,:-1].T+W[:,-1])
            row['scores']=[dict(large=float(p.mean()))for p in probs]
        n=len(row['boxes']);m=len(row['pool'])
        label=dict(zip(map(tuple,row['boxes']),styled(sc,row['boxes'],style[off:off+n],'guarded')))
        conf=probabilities(row['scores'],row['pool'],scores[ptr:ptr+m],row['geo'],label)
        off+=n;ptr+=m
        results.append(dict(sha=row['sha'],decisions={k:route(row,conf,label,*v) for k,v in
            dict(M=('M',.0),P=('old',.64),candidate=('kernel',.54),low=('old',.22)).items()}))
    raw=(ROOT/'code/review.json').read_bytes()
    check(sha(raw)=='16ea04deeaad153d380e17800782f3676e8af7fa34f530c114611d7c9c52b4b8','review')
    refs=json.loads(raw)
    check(len(refs)==len(results)==60 and {r['sha'] for r in results}=={r['sha']for r in refs},'frames')
    check(all(not r['front'] and not r['ignore'] for r in refs),'all negative')
    for k in results[0]['decisions']:
        print(k,sum(any(short_side(b)>=24 for b,s in r['decisions'][k])for r in results),
              sum(bool(r['decisions'][k])for r in results))
    save(D/'fresh-results.json',results)


if __name__=='__main__':main()
