"""Offline post-processor for original M boxes plus auxiliary proposals.
No country/ground truth/frame name is used as a prediction input.
"""
from pathlib import Path
import json
import numpy as np
from core35 import ROOT,CODES,iou
from proposals import extract
from fit import propose
from tsr_open_set import score_tags

class Candidate:
    def __init__(self, weights):
        self.model=dict(np.load(weights,allow_pickle=False))
        y=json.loads((ROOT/'detail/labels.json').read_bytes())
        keep=[i for i,r in enumerate(y) if r['source']=='train']
        self.codes=np.array([CODES.index(y[i]['code']) for i in keep])
        ref=np.load(ROOT/'detail/train-crop.npy',mmap_mode='r')[keep]
        self.mean=ref.mean(0)
        self.gallery=self.normalize(ref)

    def normalize(self,x):
        z=x-self.mean
        return z/np.maximum(1e-6,np.linalg.norm(z,axis=1,keepdims=True))

    def decide(self,rows,boxes,features):
        scored=propose(rows,self.model)
        primary=[(b,q,old) for b,q,old,_,_ in scored if q is not None]
        extra=[];review=[];fixed=[]
        for b,q,old,label,p in sorted(scored,key=lambda z:-z[-1]):
            if label=='Other' or (q is not None and old!='Other'): continue
            if p<(.35 if q is not None else .8):continue
            if q is None and any(iou(b,k)>=.4 for k,_,_ in primary+extra):continue
            v=self.normalize(features[boxes.index(b):boxes.index(b)+1])[0]
            scores=self.gallery@v
            ix=np.argpartition(-scores,7)[:7]
            w=np.exp(12*(scores[ix]-scores[ix].max()))
            lab=CODES.index(label)
            votes=int(sum(self.codes[ix]==lab))
            ratio=float(w[self.codes[ix]==lab].sum()/w.sum())
            support=float(scores[ix].max())
            if q is None:
                if votes>=5 and ratio>=.70:extra.append((b,float(.01*p),label))
            elif votes>=5 and ratio>.80 and support>.45:
                if votes==7 and ratio>.98 and support>.60 and p>=.50:
                    fixed.append((b,old,label))
                else:review.append((b,old,label))
        # Never override human annotations. Call only on pre-review detector outputs.
        mapping={tuple(b):lab for b,_,lab in fixed}
        out=[]
        for b,q,lab in primary+extra:
            label=mapping.get(tuple(b),lab)
            if label in ('max_speed','Warning_Child'):
                i=boxes.index(b)
                tag=score_tags(features[i:i+1])[0]
                if tag=='unclear':
                    review.append((b,label,'Other'))
                elif tag=='outside' or (label=='max_speed' and tag in ('weight','height')) or (label=='Warning_Child' and tag=='rocks'):
                    fixed.append((b,label,'Other'))
                    label='Other'
            out.append((b,q,label))
        return out,review,fixed

    def predict(self,proposal,sc,crops,features):
        return self.decide(extract(proposal,sc,crops,features),proposal['boxes'],features)
