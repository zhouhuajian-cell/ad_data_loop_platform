"""Single score cache with two intervention arms and paired speed checks, image-only inputs."""
import os,sys,json
import numpy as np
from rc15_freeze import ROOT,M,SIGN,read,save,check,sha
from rc15_detect import setup
from rc15_learn import OUT,load_model,SIGNS,TOP,INIT,WHOLE
from rc15_joint import WEAK

PAIR=('83e3d7735aadf68139a5a7691129187e90111f2f171a6cd97fe13de28bed109c',
      'c12e527df856ac1341ea109542150cc7a4fdfd78d67c14b7147303568af8a04d')


def main(splits,extra=False):
    setup()
    sys.path.insert(0,str(WEAK))
    from rc15_weak import Expert,tensors
    from rc11_common import lease
    from rc12_signnet import normalize
    import torch
    plan={'base':(SIGNS/'run/final.pt',INIT),'whole':(TOP/'whole.pt',WHOLE)}
    for seed in [1501,1502,1503]:
        c=read(OUT/('control%d'%seed)/'done.json');r=read(OUT/('real%d'%seed)/'done.json')
        check(c['base_order']==r['base_order'] and c['labels']==r['labels'],'controls')
        for arm,info in zip(['control','real'],[c,r]):
            key=arm+str(seed)
            plan[key]=(OUT/key/'model.pt',info['sha'])
    if extra:
        plan={}
        for seed in [1501,1502,1503]:
            folder=OUT/('extended%d'%seed)
            stamp=read(folder/'done.json')
            control=read(OUT/('control%d'%seed)/'done.json')
            check(stamp['base_order']==control['base_order'] and stamp['labels']==control['labels'],'unpaired')
            plan[stamp['arm']+str(seed)]=(folder/'model.pt',stamp['sha'])
    with lease(),torch.inference_mode():
        torch.backends.cudnn.allow_tf32=False
        torch.backends.cuda.matmul.allow_tf32=False
        models={k:load_model(*v).eval().cuda() for k,v in plan.items()}
        weak=[] if extra else [Expert(WEAK/f,pin).model.cuda() for f,pin in zip(('weak.pt','second.pt'),PAIR)]
        check(all(not layer.training for net in [*models.values(),*weak] for layer in net.modules()),'training layers enabled')
        for name in splits:
            d=ROOT/'cache'/name
            a=np.load(d/'crop.npy',mmap_mode='r')
            c=np.load(d/'wide.npy',mmap_mode='r')
            check(len(c)==len(a)==sum(len(t['boxes']) for t in read(d/'index.json')),'input count')
            scores={k:[] for k in list(plan)+(['weak0','weak1'] if weak else [])}
            for start in range(0,len(a),176):
                x=normalize(torch.from_numpy(a[start:start+176].copy()).cuda())
                for k,m in models.items():scores[k].append(m(x)[:,:36].softmax(1).cpu().numpy())
                y=tensors(c[start:start+176].copy()).cuda()
                for i,m in enumerate(weak):scores['weak'+str(i)].append(m(y).softmax(1).cpu().numpy())
                if start%8800==0:print('score',name,start,len(a))
            allscores={k:np.concatenate(v) for k,v in scores.items()}
            check(all(np.isfinite(x).all() for x in allscores.values()),'invalid score')
            check(torch.cuda.mem_get_info()[0]>>20>3200,'memory')
            f=d/('extended.npz' if extra else 'eval.npz')
            with f.open('xb') as stream:np.savez(stream,**allscores)
            save(d/('extended.json' if extra else 'verified.json'),dict(count=len(a),digest=sha(f.read_bytes()),weights={k:v[1] for k,v in plan.items()}))
            print('done',name,len(a))


if __name__=='__main__':main(sys.argv[2:],True) if sys.argv[1]=='extended-models' else main(sys.argv[1:])
