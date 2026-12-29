"""Cross-device argmax and routing parity check, no production RPC."""
from rc14_infer import S,D,X,config,sha,check,net,read,normalize
import sys,gzip


def main():
    config()
    import torch,numpy as np
    sys.path.insert(0,str(X.parent/'v3-ro-20261226'))
    from tsr_training_guard import training_lease
    check(sha(D/'whole.pt')=='7bfce8ad239e0ba0bb68192e3e408415f1178de733a5156cf2099b9a980be12c','weights')
    w=torch.load(D/'whole.pt',weights_only=True,map_location='cpu')
    arr=np.load(D/'first.npy',mmap_mode='r')
    cpu=np.frombuffer(gzip.decompress((D/'whole.gz').read_bytes()),dtype=np.uint8).reshape(-1,3)[:,0]
    torch.set_num_threads(2)
    with training_lease(),torch.inference_mode():
        check(torch.cuda.mem_get_info()[0]>>20>8000,'capacity')
        torch.cuda.set_per_process_memory_fraction(.35)
        m=net(36,len(read(S/'run/done.json')['speeds']))
        m.load_state_dict(w['weights'])
        m.eval().cuda()
        for exact in (False,True):
            torch.backends.cudnn.allow_tf32=not exact
            torch.backends.cuda.matmul.allow_tf32=False
            y=np.concatenate([m(normalize(torch.from_numpy(arr[i:i+192].copy()).cuda()))[:,:36].softmax(1).cpu().numpy()
                              for i in range(0,len(arr),192)])
            q=np.load(D/'confidence.npy')
            print('exact',exact,'n',len(cpu),'class_changes',int((y.argmax(1)!=cpu).sum()),
                  'confidence_gate_differences',[int(((q>=t)!=(y.max(1)>=t)).sum()) for t in (.9,.95)])


if __name__=='__main__':main()
