"""Recheck model identity and export only the winning class probability for offline routing."""
import sys
import gzip
from rc14_infer import D,S,X,config,classifier,sha,check,net,read,normalize


def main():
    config()
    import torch,numpy as np
    check(sha(D/'whole.pt')=='7bfce8ad239e0ba0bb68192e3e408415f1178de733a5156cf2099b9a980be12c','model')
    weights=torch.load(D/'whole.pt',weights_only=True,map_location='cpu')
    arr=np.load(D/'first.npy',mmap_mode='r')
    cpu=np.frombuffer(gzip.decompress((D/'whole.gz').read_bytes()),dtype=np.uint8).reshape(-1,3)
    torch.set_num_threads(3)
    with torch.inference_mode():
        m=net(36,len(read(S/'run/done.json')['speeds']))
        m.load_state_dict(weights['weights'])
        m.eval()
        a=np.concatenate([m(normalize(torch.from_numpy(arr[i:i+128].copy())))[:,:36].softmax(1).cpu().numpy()
                          for i in range(0,len(arr),128)])
    check(np.isfinite(a).all() and np.array_equal(cpu[:,0],a.argmax(1)),'class drift')
    np.save(D/'confidence.npy',a.max(1))
    print('validated',len(a),sha(D/'confidence.npy'))


if __name__=='__main__':main()
