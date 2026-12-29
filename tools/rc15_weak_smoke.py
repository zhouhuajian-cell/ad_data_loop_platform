"""Match the callable expert against serial inference on the original BGR frames."""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import torch

from rc15_weak import Expert, tensors
from rc15_weak_data import OUT, RAW, check, check_host, digest, load_rows
from rc15_weak_eval import assignments


def main():
    check_host()
    torch.set_num_threads(3)
    torch.set_num_interop_threads(1)
    paths={t['sha']:Path(t['path']) for t in load_rows('val')}
    path=OUT/'weak.pt'
    expert=Expert(path,digest(path))
    windows=np.load(OUT/'eval.npy',mmap_mode='r')
    index={(r['sha'],tuple(r['box'])):i for i,r in enumerate(json.loads((OUT/'eval.json').read_bytes()))}
    first=set()
    count=0
    for sid,cc,gt,rows in assignments():
        if cc in first:
            continue
        p=paths[sid]
        check(p.resolve()==p and RAW in p.parents and p.stat().st_dev==OUT.stat().st_dev,'input')
        raw=p.read_bytes()
        check(hashlib.sha256(raw).hexdigest()==sid,'input changed')
        im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
        for b,q,prob,k in rows:
            res=expert.predict(im,b,cc,q,prob)
            if res['reason']=='outside_scope':
                continue
            first.add(cc)
            window=windows[index[sid,tuple(b)]]
            with torch.inference_mode():
                score=expert.model(tensors(np.stack([window]))).softmax(1).max().item()
            check(abs(score-res['confidence'])<1e-6,'serial mismatch')
            count+=1
    check(len(first)==7,'country coverage')
    print('full-frame API smoke',sorted(first),count,'boxes')


if __name__=='__main__':
    main()
