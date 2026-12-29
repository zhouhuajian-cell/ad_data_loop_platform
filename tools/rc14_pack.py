"""Score adaptation only after the base pass completes, export class decisions, no images."""
from rc14_focus import score
from rc14_infer import D,sha,check
import gzip,json


if __name__=='__main__':
    import numpy as np
    check(sha(D/'adapt.pt')=='004f92eeb272eebe2fb38b63d9dc1e689024386057458ce98b28ac34f4861b24','adapt weights')
    score()
    v=np.load(D/'views.npy')
    a=np.load(D/'adapt.npy')
    check(len(v)==len(a) and v.shape[1:]==(3,36) and np.isfinite(v).all(),'shape')
    mean=v.mean(axis=1)
    first=v[:,0]
    mixed=.5*first+.5*a
    full=.5*mean+.5*a
    # Threshold applies to the original three-view consensus only.
    scores=np.stack([first.argmax(1),mean.argmax(1),mean.max(1)>=.8,
                     mixed.argmax(1),full.argmax(1)],axis=1).astype(np.uint8)
    with gzip.open(D/'classes.gz','wb') as f:f.write(scores.tobytes())
    for f in ['truth.gz','classes.gz','inputs.gz']:print(f,sha(D/f))
