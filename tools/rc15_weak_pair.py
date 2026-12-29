"""Pair two train-only CPU specialists. Routes do not use geography or source identity."""
import json
import math
import numpy as np

if __package__:
    from .rc15_weak import Expert, commit_label, tensors
    from .rc15_weak_data import LABELS,OUT,check,check_host,digest,context,edge
else:
    from rc15_weak import Expert, commit_label, tensors
    from rc15_weak_data import LABELS,OUT,check,check_host,digest,context,edge


MODES=('paired_speed','paired','rare_probe','second_speed')
RARE={LABELS[i] for i in (5,8,10)}


def decide_pair(original,prob,a,b,mode):
    """Both experts must agree before changing a label in the paired modes."""
    check(mode in MODES,'unknown expert mode')
    check(not isinstance(prob,(bool,np.bool_)) and math.isfinite(prob) and 0<=prob<=1,'prior')
    check(all(x.shape==(len(LABELS),) and np.isfinite(x).all() and x.min()>=0
              and abs(float(x.sum())-1)<.0001 for x in (a,b)),'expert vectors')
    x,y=int(a.argmax()),int(b.argmax())
    raw=LABELS[x]
    if mode=='second_speed':
        return commit_label(original,LABELS[y],float(b[y]),prob,float(np.sort(b)[-2]),'speed')
    if x!=y:
        return original,'disagreement'
    if original not in LABELS or original==raw or raw=='Other':
        return original,'preserve'
    us=float(a[x]);them=float(b[y])
    average=math.sqrt(us*them)
    # Speed-only edits. Disallow non-speed promotions if the sign is ambiguous.
    if original=='max_speed' and raw in LABELS[2:5]:
        valid=average>=.70 and min(us,them)>=.50
    elif mode=='paired_speed':
        return original,'outside_speed'
    elif raw in RARE and mode=='rare_probe':
        valid=average>=.75 and min(us,them)>=.55
    elif mode=='rare_probe':
        return original,'outside_rare'
    else:
        cutoff=.94 if (prob>=.96 or original=='Other' or raw in RARE) else .85
        valid=average>=cutoff and min(us,them)>=.75
    return (raw,'candidate') if valid else (original,'uncertain')


class PairedExpert:
    def __init__(self,primary,primary_sha,secondary,secondary_sha):
        check(primary_sha!=secondary_sha,'two independent models required')
        self.first=Expert(primary,primary_sha)
        self.second=Expert(secondary,secondary_sha)

    def predict(self,image,box,country,original,original_confidence,mode='paired_speed'):
        import torch
        check(mode in MODES,'mode')
        check(isinstance(image,np.ndarray) and image.ndim==3 and image.dtype==np.uint8 and image.shape[2]==3,'BGR')
        x,y,u,v=box
        check(0<=x<u<=image.shape[1] and 0<=y<v<=image.shape[0],'bounds')
        check(original and isinstance(country,str) and len(country)==2 and country.isalpha(),'metadata')
        check(not isinstance(original_confidence,(bool,np.bool_)) and
              math.isfinite(original_confidence) and 0<=original_confidence<=1,'prior')
        out=dict(code=original,original=original,original_confidence=float(original_confidence),country=country,
                 experts=[self.first.sha,self.second.sha],mode=mode,reason='outside_scope')
        if edge(box)<24 or original not in LABELS or (mode in ('paired_speed','second_speed') and original!='max_speed'):
            return out
        with torch.inference_mode():
            patches=tensors(np.stack([context(image,box)]))
            a,b=[m.model(patches).softmax(1)[0].numpy() for m in (self.first,self.second)]
        label,reason=decide_pair(original,original_confidence,a,b,mode)
        out.update(code=label,reason=reason,expert_labels=[LABELS[int(x.argmax())] for x in (a,b)],
                   confidences=[float(x.max()) for x in (a,b)])
        return out


def run():
    import torch
    from rc15_weak_eval import predict,report
    check_host()
    torch.set_num_threads(3)
    torch.set_num_interop_threads(1)
    first,second=OUT/'weak.pt',OUT/'second.pt'
    a,b=digest(first),digest(second)
    check(a=='83e3d7735aadf68139a5a7691129187e90111f2f171a6cd97fe13de28bed109c','prior weights')
    first_scores=predict(first,a)
    second_scores=predict(second,b)
    check(first_scores.keys()==second_scores.keys(),'alignment')
    evidence={key:(s,second_scores[key]) for key,s in first_scores.items()}
    print('weight hashes',a,b,flush=True)
    results=report(evidence,['base',*MODES],pair=decide_pair)
    results['weights']=[a,b]
    with (OUT/'pair-summary.json').open('x') as f:json.dump(results,f,allow_nan=False)
    for mode in results['data']:
        print(mode,results['data'][mode]['all']['TOTAL'],results['changes'][mode])
        print(dict(results['errors'][mode].most_common(8)))
    print('done',digest(OUT/'pair-summary.json'))


if __name__=='__main__':
    run()
